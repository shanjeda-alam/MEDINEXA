from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, release
from app.models import AuthToken, User


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(user: User, expires_minutes: int | None = None) -> str:
    minutes = expires_minutes if expires_minutes is not None else settings.JWT_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "tv": user.token_version or 0,
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication session.",
        ) from exc


VERIFY_EMAIL = "verify_email"
RESET_PASSWORD = "reset_password"
TOKEN_LIFETIME = {VERIFY_EMAIL: timedelta(hours=48), RESET_PASSWORD: timedelta(minutes=30)}


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_email_token(db: Session, user: User, purpose: str) -> str:
    """Make a single-use link token. Only its hash is stored; older ones stop working."""
    token = secrets.token_urlsafe(32)
    db.query(AuthToken).filter(
        AuthToken.user_id == user.id, AuthToken.purpose == purpose
    ).delete(synchronize_session=False)
    db.add(AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=_token_hash(token),
        email=user.email,
        expires_at=utc_now() + TOKEN_LIFETIME[purpose],
    ))
    db.commit()
    return token


def consume_email_token(db: Session, token: str, purpose: str) -> User:
    """Use up a token and return its account. The caller commits."""
    row = (
        db.query(AuthToken)
        .filter(AuthToken.token_hash == _token_hash(token), AuthToken.purpose == purpose)
        .with_for_update()
        .first()
    )
    user = db.get(User, row.user_id) if row else None
    if row is None or user is None or row.expires_at < utc_now() or row.email != user.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This link is not valid or has expired. Please request a new one.",
        )
    db.delete(row)
    return user


def verify_csrf_origin(request: Request) -> None:
    """Defense-in-depth CSRF check for cookie-authenticated state-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != settings.FRONTEND_ORIGIN.rstrip("/"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-origin request blocked.",
        )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )

    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    release(db)
    if user is None or payload.get("tv") != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has ended. Please log in again.",
        )
    if user.suspended_at is not None:
        raise suspended_error()
    return user


def suspended_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="This account is suspended. Please contact support.",
    )


def require_role(*roles: str):
    """Dependency that lets only active accounts with one of these roles through."""

    def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this page.",
            )
        return user

    return check
