from datetime import datetime, timedelta, timezone
import secrets
import bcrypt
import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import PatientProfile, User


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


def create_access_token(user_id: int, email: str, expires_minutes: int | None = None) -> str:
    minutes = expires_minutes if expires_minutes is not None else settings.JWT_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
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


def verify_supabase_access_token(access_token: str) -> dict:
    """Verify a Supabase Auth JWT via SUPABASE_JWT_SECRET or Supabase /auth/v1/user."""
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Supabase access token.",
        )

    if settings.SUPABASE_JWT_SECRET:
        try:
            payload = jwt.decode(
                access_token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
            email = (payload.get("email") or "").strip().lower()
            if not email:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Supabase token does not contain a verified email.",
                )
            user_meta = payload.get("user_metadata") or {}
            full_name = (
                user_meta.get("full_name")
                or user_meta.get("name")
                or email.split("@")[0]
            )
            return {"email": email, "full_name": str(full_name).strip()[:150]}
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase session token.",
            ) from exc

    if settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY:
        try:
            resp = httpx.get(
                f"{settings.SUPABASE_URL}/auth/v1/user",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "apikey": settings.SUPABASE_ANON_KEY,
                },
                timeout=8.0,
            )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not reach Supabase Auth service to verify token.",
            ) from exc

        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase session.",
            )
        data = resp.json()
        email = (data.get("email") or "").strip().lower()
        if not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Supabase user does not have an email address.",
            )
        user_meta = data.get("user_metadata") or {}
        full_name = (
            user_meta.get("full_name")
            or user_meta.get("name")
            or email.split("@")[0]
        )
        return {"email": email, "full_name": str(full_name).strip()[:150]}

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "Supabase Auth is not configured on the backend yet. "
            "Set SUPABASE_JWT_SECRET or SUPABASE_URL + SUPABASE_ANON_KEY in backend/.env."
        ),
    )


def get_or_create_user_from_supabase(db: Session, email: str, full_name: str) -> User:
    """Find or provision a local patient user record for an authenticated Supabase user."""
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None:
        user = User(
            full_name=full_name or normalized_email.split("@")[0],
            email=normalized_email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
        )
        db.add(user)
        db.flush()
        db.add(PatientProfile(user_id=user.id))
        db.commit()
        db.refresh(user)
    return user


def verify_csrf_origin(request: Request) -> None:
    """Defense-in-depth CSRF check for cookie-authenticated state-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("origin")
    allowed = {o.strip().rstrip("/") for o in settings.FRONTEND_ORIGIN.split(",") if o.strip()}
    if origin and origin.rstrip("/") not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-origin request blocked.",
        )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        bearer_token = auth_header[7:].strip()
        supa_info = verify_supabase_access_token(bearer_token)
        return get_or_create_user_from_supabase(
            db,
            email=supa_info["email"],
            full_name=supa_info["full_name"],
        )

    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )

    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return user
