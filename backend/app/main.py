import asyncio
from contextlib import asynccontextmanager
import logging
from pathlib import Path
import sys
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from datetime import timedelta
from sqlalchemy import func, text
from sqlalchemy import inspect
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm import Session, joinedload

from app import audit, data_service
from app.admin import router as admin_router
from app.admin_doctors import router as admin_doctors_router
from app.ai_service import (
    AIServiceError,
    analyze_medical_image,
    format_image_analysis_markdown,
    generate_assistant_reply,
    is_vision_model_configured,
)
from app.config import settings
from app.data_service import (
    get_doctor_by_id,
    get_hospital_by_id,
    get_hospital_doctors,
    list_hospitals,
    search_dhaka_directory,
    search_doctors,
    search_donors,
)
from app import appointments, blood, booking, emergency, lab, payments, prescriptions, record_store, records
from app import doctor as doctor_api
from app.document_store import purge_old
from app.database import ReleasingRoute, SessionLocal, engine, get_db, release
from app.mailer import send_link_email
from app.image_safety import UnsafeImageError, sanitize_upload
from app.hospital_service import (
    HospitalServiceError,
    geocode_place_osm,
    search_nearby_hospitals_osm,
)
from app.rate_limit import (
    DAY,
    HOUR,
    MINUTE,
    ai_usage_wait,
    check_password_attempts,
    client_ip,
    enforce,
    record_password_failure,
)
from app.safety import classify_emergency, emergency_guidance
from app.models import AuthToken, BloodRequest, ChatHistory, Notification, PatientProfile, User
from app.schemas import (
    AuthOptionsResponse,
    AuthResponse,
    BloodBankResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    EmailRequest,
    Language,
    LanguageRequest,
    MessageResponse,
    BloodRequestCreate,
    BloodRequestOut,
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    DhakaDirectoryResponse,
    DoctorOut,
    DoctorsResponse,
    GeocodeResponse,
    HospitalDetailResponse,
    HospitalsListResponse,
    ImageAnalysisResponse,
    IndustrialDefectResponse,
    IndustrialDefectStatusResponse,
    LoginRequest,
    NearbyHospitalsRequest,
    NearbyHospitalsResponse,
    PatientProfileOut,
    PatientProfileUpdate,
    RegisterRequest,
    ResetPasswordRequest,
    TokenRequest,
    UserOut,
    VisionStatusResponse,
)
from app.security import (
    RESET_PASSWORD,
    VERIFY_EMAIL,
    consume_email_token,
    create_access_token,
    create_email_token,
    utc_now,
    get_current_user,
    decode_access_token,
    hash_password,
    suspended_error,
    verify_csrf_origin,
    verify_password,
)

logger = logging.getLogger("medinexa.api")

PATIENT_TABLES = ("users", "auth_tokens", "patient_profiles", "chat_history", "blood_requests")
ALL_TABLES = PATIENT_TABLES + (
    "hospitals", "doctors", "doctor_hospitals", "audit_logs", "hidden_listings", "site_settings",
    "doctor_profiles", "doctor_documents", "notifications", "doctor_availability", "doctor_time_off",
    "appointments", "donor_profiles", "donor_requests", "donor_contacts", "user_reports",
    "medical_records", "record_files", "record_shares", "lab_readings", "prescriptions",
    "payments", "ambulance_providers", "emergency_contacts",
)


def _check_database_ready() -> None:
    """Stop with a clear message if a migration has not been applied."""
    with engine.connect() as connection:
        inspector = inspect(connection)
        outdated = set(ALL_TABLES) - set(inspector.get_table_names(schema="public"))
        if not outdated:
            columns = {c["name"] for c in inspector.get_columns("users")}
            outdated = {"role", "email_verified_at", "token_version", "ai_image_consent_at"} - columns
            visits = {c["name"] for c in inspector.get_columns("appointments")}
            outdated |= {"shared_name", "version", "fee", "reminded_at"} - visits
        if outdated:
            raise RuntimeError(
                "The database is not up to date (missing: " + ", ".join(sorted(outdated)) + "). "
                "Run backend/database/version_check.sql, then follow Step 4 in DEPLOYMENT_GUIDE.md."
            )
        # Older code could create tables by itself, without the rules in the migration files.
        rules = connection.execute(text(
            "SELECT (SELECT count(*) FROM pg_constraint WHERE conname = 'doctor_profiles_status_check') "
            "+ (SELECT count(*) FROM pg_trigger WHERE tgname IN ('audit_logs_no_change', 'prescriptions_no_rewrite', 'payments_no_rewrite')) "
            "+ (SELECT count(*) FROM pg_constraint WHERE conname IN "
            "('appointments_doctor_overlap', 'appointments_patient_overlap'))"
        )).scalar()
        if rules != 6:
            raise RuntimeError(
                "Some tables were not made by the migration files, so their safety rules are missing. "
                "Do not start. See 'Tables without their rules' in DEPLOYMENT_GUIDE.md."
            )
        unprotected = connection.execute(
            text(
                "SELECT c.relname FROM pg_class c "
                "WHERE c.relnamespace = 'public'::regnamespace "
                "AND c.relkind IN ('r', 'p') AND NOT c.relrowsecurity "
                "AND c.relname = ANY(:names) ORDER BY 1"
            ),
            {"names": list(ALL_TABLES)},
        ).scalars().all()
    if unprotected:
        message = (
            "Row-level security is OFF on: " + ", ".join(unprotected)
            + ". See 'When a database check is not OK' in DEPLOYMENT_GUIDE.md."
        )
        if settings.is_production:
            raise RuntimeError(message)
        logger.warning(message)


def _purge_documents() -> None:
    with SessionLocal() as db:
        purge_old(db)
        booking.forget_shared(db)
        blood.clean_up(db)
        records.clean_up(db)


async def _daily_cleanup() -> None:
    """Keeps the privacy page's promise even when the server is not restarted."""
    while True:
        await asyncio.sleep(24 * 60 * 60)
        try:
            await run_in_threadpool(_purge_documents)
        except Exception as exc:
            logger.error("Document cleanup failed: %s", type(exc).__name__)


def _regular_work() -> None:
    """Reminders, and payments whose message got lost."""
    with SessionLocal() as db:
        jobs = booking.remind(db)
    with SessionLocal() as db:
        jobs += payments.tidy(db)
    for job in dict.fromkeys(j for j in jobs if j):
        send_link_email(*job)


async def _every_ten_minutes() -> None:
    while True:
        await asyncio.sleep(10 * 60)
        try:
            await run_in_threadpool(_regular_work)
        except Exception as exc:
            logger.error("Regular work failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Only the migration files make tables, because they also add the access rules.
    _check_database_ready()
    with engine.begin() as connection:
        inspector = inspect(connection)
        if "doctors" in inspector.get_table_names():
            columns = {column["name"] for column in inspector.get_columns("doctors")}
            doctor_migrations = (
                ("external_key", "VARCHAR(255) NULL"),
                ("department", "VARCHAR(200) NULL"),
                ("designation", "VARCHAR(200) NULL"),
                ("chamber_address", "VARCHAR(500) NULL"),
                ("phone", "VARCHAR(100) NULL"),
                ("schedule", "VARCHAR(300) NULL"),
                ("image_url", "VARCHAR(500) NULL"),
                ("source_url", "VARCHAR(500) NULL"),
                ("last_verified_at", "TIMESTAMP NULL"),
                ("created_at", "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"),
            )
            for name, definition in doctor_migrations:
                if name not in columns:
                    connection.execute(text(f"ALTER TABLE doctors ADD COLUMN {name} {definition}"))
            if "external_key" not in columns:
                connection.execute(text(
                    "UPDATE doctors SET external_key = CONCAT('legacy-doctor:', id) "
                    "WHERE external_key IS NULL"
                ))
                if connection.dialect.name == "mysql":
                    connection.execute(text(
                        "ALTER TABLE doctors MODIFY COLUMN external_key VARCHAR(255) NOT NULL"
                    ))
                else:
                    connection.execute(text(
                        "ALTER TABLE doctors ALTER COLUMN external_key SET NOT NULL"
                    ))
                connection.execute(text(
                    "CREATE UNIQUE INDEX ix_doctors_external_key ON doctors (external_key)"
                ))
    with SessionLocal() as db:
        record_store.check_key(db)
        data_service.refresh_visibility(db)
        purge_old(db)
        booking.forget_shared(db)
        blood.clean_up(db)
        records.clean_up(db)
    jobs = [asyncio.create_task(_daily_cleanup()), asyncio.create_task(_every_ten_minutes())]
    yield
    for job in jobs:
        job.cancel()


app = FastAPI(
    title="Medinexa AI API",
    version="1.0.0",
    lifespan=lifespan,
    # Interactive API docs are for development only.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)
app.router.route_class = ReleasingRoute

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Health data must not be kept in browser or proxy caches.
    response.headers["Cache-Control"] = "no-store"
    if settings.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def _unreadable(detail: str | list) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=422)


@app.exception_handler(RequestValidationError)
async def invalid_input(_: Request, exc: RequestValidationError):
    # The rejected value is not sent back: it can be a password, or text that cannot be encoded.
    return _unreadable([{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()])


@app.exception_handler(DataError)
@app.exception_handler(UnicodeEncodeError)
async def unusable_value(_: Request, exc: Exception):
    """A hidden control character or a number that the database cannot hold."""
    return _unreadable("Some of the text or numbers cannot be used. Please check and try again.")


@app.exception_handler(PoolTimeoutError)
@app.exception_handler(OperationalError)
async def database_busy(_: Request, exc: Exception):
    logger.error("Database not available: %s", type(exc).__name__)
    return JSONResponse(
        {"detail": "The service is busy right now. Please try again in a minute."},
        status_code=503, headers={"Retry-After": "60"},
    )


app.include_router(admin_router)
app.include_router(admin_doctors_router)
app.include_router(doctor_api.router)
app.include_router(appointments.patient_router)
app.include_router(appointments.doctor_router)
app.include_router(appointments.admin_router)
app.include_router(blood.router)
app.include_router(blood.admin_router)
app.include_router(records.router)
app.include_router(records.doctor_router)
app.include_router(records.admin_router)
app.include_router(lab.router)
app.include_router(prescriptions.router)
app.include_router(prescriptions.doctor_router)
app.include_router(payments.router)
app.include_router(payments.doctor_router)
app.include_router(payments.admin_router)
app.include_router(emergency.router)
app.include_router(emergency.admin_router)


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
    )


ADMIN_SESSION_MINUTES = 8 * 60


def _start_session(response: Response, user: User, remember_me: bool) -> None:
    minutes = settings.JWT_EXPIRE_MINUTES if remember_me else 60 * 24
    if user.role == "admin":
        minutes = min(minutes, ADMIN_SESSION_MINUTES)
    _set_session_cookie(response, create_access_token(user, expires_minutes=minutes), minutes * 60)


def _user_with_profile(db: Session, user_id: int) -> User:
    return db.query(User).options(joinedload(User.profile)).filter(User.id == user_id).one()


def _set_session_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "service": "Medinexa AI API"}
    except Exception as exc:
        logger.error("Health check failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed.",
        ) from exc


@app.post(
    "/api/auth/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    enforce([(f"register:{client_ip(request)}", 10, HOUR)])

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.flush()
        db.add(PatientProfile(user_id=user.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    db.refresh(user)

    _start_session(response, user, remember_me=False)
    if settings.email_enabled:
        language = "bn" if request.headers.get("accept-language", "").startswith("bn") else "en"
        background.add_task(_send_link, user.email, VERIFY_EMAIL, language)

    answer = AuthResponse(message="Account created successfully.", user=UserOut.model_validate(user))
    release(db)  # the email is sent after this, and can be slow
    return answer


@app.post("/api/auth/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)

    normalized_email = payload.email.strip().lower()
    check_password_attempts(request, normalized_email)
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user or not verify_password(payload.password, user.password_hash):
        record_password_failure(request, normalized_email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Said only after the right password, so strangers learn nothing about the account.
    if user.suspended_at is not None:
        raise suspended_error()
    if user.role == "admin":
        audit.record(db, "admin.signed_in", actor=user, request=request, target_type="user", target_id=user.id)
        db.commit()

    _start_session(response, user, payload.remember_me)

    return AuthResponse(
        message="Logged in successfully.",
        user=UserOut.model_validate(user),
    )


@app.get("/api/auth/options", response_model=AuthOptionsResponse)
def auth_options(db: Session = Depends(get_db)):
    return AuthOptionsResponse(
        email_enabled=settings.email_enabled, doctor_registration=settings.doctor_registration_enabled,
        doctor_listings=data_service.listing_counts()["visible"], booking=booking.booking_open(db),
        blood=blood.is_open(db),
        records=records.service_open(db, "records"),
        lab_ai=records.service_open(db, "records") and records.service_open(db, "lab_ai"),
        prescriptions=records.service_open(db, "prescriptions"),
        payments=payments.shown_mode(db), ai_provider=settings.ai_provider_name,
    )


def _send_link(email: str, purpose: str, language: str) -> None:
    """Runs after the response, so its timing never reveals whether an account exists."""
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()
        if user is None or (purpose == VERIFY_EMAIL and user.email_verified_at):
            return
        token = create_email_token(db, user, purpose)
        page = "verify-email" if purpose == VERIFY_EMAIL else "reset-password"
        # After '#', so the token is never sent to a server or written to its logs.
        send_link_email(user.email, purpose, f"{settings.FRONTEND_ORIGIN}/{page}#token={token}", language)


def _require_email_service() -> None:
    if not settings.email_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email is not available right now. Please contact support.",
        )


@app.post("/api/auth/forgot-password", response_model=MessageResponse)
def forgot_password(payload: EmailRequest, request: Request, background: BackgroundTasks):
    verify_csrf_origin(request)
    _require_email_service()
    email = payload.email.strip().lower()
    enforce([(f"mail-ip:{client_ip(request)}", 10, HOUR), (f"mail:{email}", 3, HOUR)])
    background.add_task(_send_link, email, RESET_PASSWORD, payload.language)
    return MessageResponse(
        message="If an account uses this email, we have sent a link to reset the password."
    )


@app.post("/api/auth/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    verify_csrf_origin(request)
    enforce([(f"token:{client_ip(request)}", 20, HOUR)])
    user = consume_email_token(db, payload.token, RESET_PASSWORD)
    user.password_hash = hash_password(payload.password)
    # Opening the emailed link proves the address belongs to this person.
    user.email_verified_at = user.email_verified_at or utc_now()
    user.token_version = User.token_version + 1
    audit.record(db, "account.password_reset", actor=user, target_type="user", target_id=user.id)
    db.commit()
    return MessageResponse(message="Your password has been changed. Please sign in.")


@app.post("/api/auth/verify-email", response_model=MessageResponse)
def verify_email(payload: TokenRequest, request: Request, db: Session = Depends(get_db)):
    verify_csrf_origin(request)
    enforce([(f"token:{client_ip(request)}", 20, HOUR)])
    user = consume_email_token(db, payload.token, VERIFY_EMAIL)
    user.email_verified_at = user.email_verified_at or utc_now()
    db.commit()
    return MessageResponse(message="Your email address is confirmed.")


@app.post("/api/auth/resend-verification", response_model=MessageResponse)
def resend_verification(
    payload: LanguageRequest,
    request: Request,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
):
    verify_csrf_origin(request)
    _require_email_service()
    enforce([(f"mail:{current_user.email}", 3, HOUR)])
    background.add_task(_send_link, current_user.email, VERIFY_EMAIL, payload.language)
    return MessageResponse(message="We have sent a confirmation link to your email.")


def _confirm_password(request: Request, user: User, password: str) -> None:
    check_password_attempts(request, user.email)
    if not verify_password(password, user.password_hash):
        record_password_failure(request, user.email)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="That password is not correct."
        )


@app.post("/api/auth/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    _confirm_password(request, current_user, payload.current_password)
    current_user.password_hash = hash_password(payload.new_password)
    current_user.token_version = User.token_version + 1
    db.query(AuthToken).filter(AuthToken.user_id == current_user.id).delete()
    audit.record(db, "account.password_changed", actor=current_user, target_type="user", target_id=current_user.id)
    db.commit()
    db.refresh(current_user)
    # Other devices are signed out; this one gets a fresh session.
    _start_session(response, current_user, remember_me=False)
    return MessageResponse(message="Your password has been changed.")


@app.get("/api/account/export")
def export_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything stored about the signed-in patient, except password and token hashes."""
    enforce([(f"export:{current_user.id}", 5, HOUR)])
    user = _user_with_profile(db, current_user.id)
    chats = db.query(ChatHistory).filter(ChatHistory.patient_id == user.id).order_by(ChatHistory.id)
    requests = db.query(BloodRequest).filter(BloodRequest.patient_id == user.id).order_by(BloodRequest.id)
    data = {
        "exported_at": utc_now(),
        "account": {
            **UserOut.model_validate(user).model_dump(exclude={"profile"}),
            "email_verified_at": user.email_verified_at,
            "photo_consent_last_given_at": user.ai_image_consent_at,
        },
        "profile": PatientProfileOut.model_validate(user.profile).model_dump() if user.profile else None,
        "chat_history": [ChatMessageOut.model_validate(c).model_dump() for c in chats],
        "blood_requests": [BloodRequestOut.model_validate(r).model_dump() for r in requests],
        "appointments": appointments.export_data(db, user.id),
        "notifications": [
            {"kind": n.kind, "created_at": n.created_at, "read_at": n.read_at}
            for n in db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.id)
        ],
        **blood.export_data(db, user.id),
        **records.export_data(db, user.id),
        **prescriptions.export_data(db, user.id),
        **payments.export_data(db, user.id),
        **emergency.export_data(db, user.id),
        **doctor_api.export_data(db, user.id),
    }
    return JSONResponse(
        jsonable_encoder(data),
        headers={"Content-Disposition": 'attachment; filename="medinexa-my-data.json"'},
    )


@app.post("/api/account/delete", response_model=MessageResponse)
def delete_account(
    payload: DeleteAccountRequest,
    request: Request,
    background: BackgroundTasks,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    _confirm_password(request, current_user, payload.password)
    if current_user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another admin must remove your admin role before you can delete this account.",
        )
    audit.record(db, "account.deleted", actor=current_user, target_type="user", target_id=current_user.id)
    # Held first, so nobody can book with this account while it is being removed.
    db.query(User.id).filter(User.id == current_user.id).with_for_update().one()
    jobs = booking.cancel_future(db, current_user.id, current_user.role) + blood.leave(db, current_user.id)
    db.flush()
    # The database removes the profile, chats, requests, appointments and links with the account.
    db.query(User).filter(User.id == current_user.id).delete(synchronize_session=False)
    db.commit()
    booking.send_later(background, *jobs)
    _clear_session_cookie(response)
    return MessageResponse(message="Your account and all its data have been deleted.")


@app.get("/api/auth/me", response_model=UserOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == current_user.id)
        .first()
    )
    return UserOut.model_validate(user)


@app.put("/api/auth/profile", response_model=PatientProfileOut)
def update_profile(
    payload: PatientProfileUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)

    profile = (
        db.query(PatientProfile)
        .filter(PatientProfile.user_id == current_user.id)
        .first()
    )
    if not profile:
        profile = PatientProfile(user_id=current_user.id)
        db.add(profile)

    profile.blood_group = payload.blood_group
    profile.division = payload.division.strip() if payload.division else None
    profile.district = payload.district.strip() if payload.district else None
    profile.area = payload.area.strip() if payload.area else None
    profile.date_of_birth = payload.date_of_birth

    db.commit()
    db.refresh(profile)
    return PatientProfileOut.model_validate(profile)


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    verify_csrf_origin(request)
    token = request.cookies.get(settings.COOKIE_NAME)
    if token:
        try:
            claims = decode_access_token(token)
            # End the session on the server too, so a copied cookie stops working.
            db.query(User).filter(
                User.id == int(claims.get("sub", 0)),
                User.token_version == claims.get("tv"),
            ).update({User.token_version: User.token_version + 1}, synchronize_session=False)
            db.commit()
        except (HTTPException, TypeError, ValueError):
            db.rollback()
    _clear_session_cookie(response)
    return {"message": "Logged out successfully."}


MEMORY_MESSAGES = 10
MEMORY_HOURS = 6
MEMORY_CHARS = 700


def _recent_turns(db: Session, user_id: int) -> list[dict[str, str]]:
    """The last few messages of this patient's current conversation, oldest first."""
    rows = (
        db.query(ChatHistory)
        .filter(
            ChatHistory.patient_id == user_id,
            ChatHistory.created_at > func.now() - timedelta(hours=MEMORY_HOURS),
        )
        .order_by(ChatHistory.id.desc())
        .limit(MEMORY_MESSAGES)
        .all()
    )
    release(db)
    return [
        {"role": "user" if row.sender == "user" else "assistant", "content": row.message[:MEMORY_CHARS]}
        for row in reversed(rows)
    ]


def _save_exchange(db: Session, user_id: int, question: str, reply: str) -> dict:
    asked = ChatHistory(patient_id=user_id, sender="user", message=question)
    answered = ChatHistory(patient_id=user_id, sender="assistant", message=reply)
    db.add(asked)
    db.add(answered)
    db.commit()
    db.refresh(asked)
    db.refresh(answered)
    release(db)
    return {
        "user_message": ChatMessageOut.model_validate(asked),
        "assistant_message": ChatMessageOut.model_validate(answered),
    }


def _reserve_ai(user_id: int, kind: str) -> None:
    wait, message = ai_usage_wait(user_id, kind)
    if wait:
        raise AIServiceError(message, status_code=429, retry_after=wait)


@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_assistant(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    enforce([(f"chat:{current_user.id}", 30, MINUTE)])

    # Checked before anything that can fail, so guidance never depends on the AI.
    emergency = classify_emergency(payload.message)
    history = await run_in_threadpool(_recent_turns, db, current_user.id)
    try:
        reply_text, mode, emergency_notice, suggested_route = await generate_assistant_reply(
            payload.message,
            emergency=emergency,
            reserve_ai=lambda: _reserve_ai(current_user.id, "chat"),
            language=payload.language,
            history=history,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after)} if exc.retry_after else None,
        ) from exc

    saved = await run_in_threadpool(_save_exchange, db, current_user.id, payload.message, reply_text)
    return ChatResponse(
        **saved,
        mode=mode,
        emergency_notice=emergency_notice,
        suggested_route=suggested_route,
    )


@app.get("/api/chat/history", response_model=list[ChatMessageOut])
def get_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    messages = (
        db.query(ChatHistory)
        .filter(ChatHistory.patient_id == current_user.id)
        .order_by(ChatHistory.created_at.desc(), ChatHistory.id.desc())
        .limit(100)
        .all()
    )
    # Newest 100, returned oldest first as before.
    return [ChatMessageOut.model_validate(m) for m in reversed(messages)]


@app.delete("/api/chat/history", response_model=MessageResponse)
def clear_chat_history(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    db.query(ChatHistory).filter(ChatHistory.patient_id == current_user.id).delete()
    db.commit()
    return MessageResponse(message="Your chat history has been deleted.")


@app.post("/api/hospitals/nearby", response_model=NearbyHospitalsResponse)
async def get_nearby_hospitals(
    payload: NearbyHospitalsRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    enforce([(f"map:{current_user.id}", 20, MINUTE)])
    try:
        hospitals = await search_nearby_hospitals_osm(
            latitude=payload.latitude,
            longitude=payload.longitude,
            radius_km=payload.radius_km,
            db=db,
        )
        return NearbyHospitalsResponse(
            hospitals=hospitals,
            radius_km=payload.radius_km,
            provider="OpenStreetMap",
        )
    except HospitalServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@app.get("/api/hospitals/geocode", response_model=GeocodeResponse)
async def geocode_location(
    q: str = Query("", max_length=200),
    current_user: User = Depends(get_current_user),
):
    enforce([(f"map:{current_user.id}", 20, MINUTE)])
    try:
        results = await geocode_place_osm(q)
        return GeocodeResponse(results=results)
    except HospitalServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@app.get("/api/dhaka-directory", response_model=DhakaDirectoryResponse)
def get_dhaka_directory(
    q: str = "",
    hospital_id: str = "",
    branch: str = "",
    area: str = "",
    specialization: str = "",
    hospital_type: str = "",
    page: int = 1,
    page_size: int = 6,
    doctor_page: int = 1,
    doctor_page_size: int = 12,
    _: User = Depends(get_current_user),
):
    return search_dhaka_directory(
        q=q,
        hospital_id=hospital_id,
        branch=branch,
        area=area,
        specialization=specialization,
        hospital_type=hospital_type,
        page=page,
        page_size=page_size,
        doctor_page=doctor_page,
        doctor_page_size=doctor_page_size,
    )


@app.get("/api/doctors", response_model=DoctorsResponse)
def get_doctors(
    q: str = "",
    branch: str = "",
    specialization: str = "",
    location: str = "",
    scope: str = "",
    page: int = 1,
    page_size: int = 50,
    _: User = Depends(get_current_user),
):
    return search_doctors(
        q=q,
        branch=branch,
        specialization=specialization,
        location=location,
        scope=scope,
        page=page,
        page_size=page_size,
    )


@app.get("/api/doctors/search", response_model=DoctorsResponse)
def search_doctors_endpoint(
    q: str = "",
    branch: str = "",
    hospital: str = "",
    specialization: str = "",
    location: str = "",
    page: int = 1,
    page_size: int = 20,
    _: User = Depends(get_current_user),
):
    return search_doctors(
        q=q,
        branch=hospital or branch,
        specialization=specialization,
        location=location,
        page=page,
        page_size=page_size,
    )


@app.get("/api/doctors/{doctor_id}", response_model=DoctorOut)
def get_doctor_detail(
    doctor_id: int,
    _: User = Depends(get_current_user),
):
    doc = get_doctor_by_id(doctor_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found.",
        )
    return doc


@app.get("/api/hospitals", response_model=HospitalsListResponse)
def get_hospitals(
    q: str = "",
    area: str = "",
    hospital_type: str = "",
    page: int = 1,
    page_size: int = 12,
    _: User = Depends(get_current_user),
):
    return list_hospitals(
        q=q,
        area=area,
        hospital_type=hospital_type,
        page=page,
        page_size=page_size,
    )


@app.get("/api/hospitals/{hospital_id}", response_model=HospitalDetailResponse)
def get_hospital_detail(
    hospital_id: str,
    _: User = Depends(get_current_user),
):
    hosp = get_hospital_by_id(hospital_id)
    if not hosp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found.",
        )
    docs = get_hospital_doctors(hospital_id)
    return HospitalDetailResponse(
        hospital=hosp,
        doctors=docs,
        imported_doctor_count=len(docs),
    )


@app.get("/api/hospitals/{hospital_id}/doctors", response_model=list[DoctorOut])
def get_hospital_doctors_endpoint(
    hospital_id: str,
    _: User = Depends(get_current_user),
):
    hosp = get_hospital_by_id(hospital_id)
    if not hosp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found.",
        )
    return get_hospital_doctors(hospital_id)


@app.get("/api/blood-bank", response_model=BloodBankResponse)
def get_blood_bank(
    blood_group: str = "",
    division: str = "",
    district: str = "",
    area: str = "",
    q: str = "",
    _: User = Depends(get_current_user),
):
    """The labelled samples. Once the real donor service is open, they are never shown again."""
    if data_service.blood_open():
        return {**search_donors(q="no sample donor"), "note": "The donor service is open. Sample records are no longer shown."}
    return search_donors(
        blood_group=blood_group,
        division=division,
        district=district,
        area=area,
        q=q,
    )


@app.post(
    "/api/blood-requests",
    response_model=BloodRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_blood_request(
    payload: BloodRequestCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    if blood.is_open(db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Please make a real blood request on the Blood Bank page.")
    enforce(
        [(f"blood:{current_user.id}", 5, HOUR), (f"blood-day:{current_user.id}", 15, DAY)],
        "You have saved several requests recently. Please wait before adding another.",
    )

    req = BloodRequest(
        patient_id=current_user.id,
        blood_group=payload.blood_group,
        units_needed=payload.units_needed,
        hospital=payload.hospital.strip(),
        division=payload.division.strip(),
        district=payload.district.strip(),
        area=payload.area.strip() if payload.area else None,
        status="Pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return BloodRequestOut.model_validate(req)


@app.get("/api/blood-requests", response_model=list[BloodRequestOut])
def list_blood_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(BloodRequest)
        .filter(BloodRequest.patient_id == current_user.id)
        .order_by(BloodRequest.created_at.desc())
        .limit(25)
        .all()
    )
    return [BloodRequestOut.model_validate(r) for r in rows]


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


CONSENT_REQUIRED = (
    "Please confirm that you agree to send this photo to the AI service before continuing."
)


def _require_photo_consent(consent: bool, user: User, db: Session) -> None:
    if not consent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=CONSENT_REQUIRED)
    user.ai_image_consent_at = utc_now()
    db.commit()


async def _read_and_validate_image(file: UploadFile) -> tuple[bytes, str]:
    """Check an upload and return a metadata-free JPEG copy of it."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload a JPEG, PNG, or WebP file.",
        )

    image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file exceeds the 5 MB size limit.",
        )
    signature_matches = {
        "image/jpeg": image_bytes.startswith(b"\xff\xd8\xff"),
        "image/png": image_bytes.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": (
            len(image_bytes) >= 12
            and image_bytes[:4] == b"RIFF"
            and image_bytes[8:12] == b"WEBP"
        ),
    }
    if not signature_matches[file.content_type]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "The uploaded file does not contain a valid "
                f"{file.content_type.removeprefix('image/').upper()} image. "
                "Please choose a valid JPEG, PNG, or WebP file."
            ),
        )
    try:
        return await sanitize_upload(image_bytes), "image/jpeg"
    except UnsafeImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@app.get("/api/chat/capabilities")
def get_chat_capabilities(_: User = Depends(get_current_user)):
    vision_ok, vision_info = is_vision_model_configured()
    return {
        "text_model": settings.ai_model,
        "vision_enabled": vision_ok,
        "vision_model": vision_info if vision_ok else None,
        "vision_note": (
            None
            if vision_ok
            else "Image analysis is not available right now."
        ),
        "max_image_bytes": MAX_IMAGE_BYTES,
        "allowed_image_types": sorted(ALLOWED_IMAGE_TYPES),
    }


@app.post("/api/chat/image", response_model=ChatResponse)
async def chat_with_image(
    request: Request,
    file: UploadFile = File(...),
    message: str = Form("", max_length=2000),
    consent: bool = Form(False),
    language: Language = Form("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    enforce([(f"upload:{current_user.id}", 10, MINUTE)])
    emergency = classify_emergency(message)
    guidance = emergency_guidance(emergency, message, language) if emergency else None
    result = None
    try:
        await run_in_threadpool(_require_photo_consent, consent, current_user, db)
        image_bytes, content_type = await _read_and_validate_image(file)
        _reserve_ai(current_user.id, "image")
        result = await analyze_medical_image(
            image_bytes=image_bytes,
            content_type=content_type,
            symptoms=message,
            language=language,
        )
    except AIServiceError as exc:
        if not guidance:
            raise HTTPException(
                status_code=exc.status_code,
                detail=exc.message,
            ) from exc
    except HTTPException:
        # A problem with the photo must not hide urgent advice.
        if not guidance:
            raise

    safe_name = (file.filename or "uploaded-image").strip()[:120]
    cleaned_note = message.strip()
    user_summary = (
        f"[{'ছবি' if language == 'bn' else 'Image'}: {safe_name}]"
        + (f"\n{cleaned_note}" if cleaned_note else "")
    )
    if result is None:
        reply_text = guidance
        mode = "safety-guidance"
    else:
        reply_text = format_image_analysis_markdown(result, language)
        if guidance:
            reply_text = f"{guidance}\n\n{reply_text}"
        mode = f"vision:{result['model']}"

    saved = await run_in_threadpool(_save_exchange, db, current_user.id, user_summary, reply_text)
    return ChatResponse(
        **saved,
        mode=mode,
        emergency_notice=bool(guidance or (result and result.get("emergency_warning"))),
        suggested_route=None,
    )


@app.get("/api/image-analysis/status", response_model=VisionStatusResponse)
def image_analysis_status(_: User = Depends(get_current_user)):
    vision_ok, vision_info = is_vision_model_configured()
    return VisionStatusResponse(
        vision_enabled=vision_ok,
        text_model=settings.ai_model,
        vision_model=vision_info if vision_ok else None,
        note=(
            None
            if vision_ok
            else "Image analysis is not available right now."
        ),
    )


@app.post("/api/image-analysis", response_model=ImageAnalysisResponse)
async def image_analysis(
    request: Request,
    file: UploadFile = File(...),
    symptoms: str = Form("", max_length=2000),
    consent: bool = Form(False),
    language: Language = Form("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    enforce([(f"upload:{current_user.id}", 10, MINUTE)])
    emergency = classify_emergency(symptoms)
    guidance = emergency_guidance(emergency, symptoms, language) if emergency else None

    def with_guidance(detail: str) -> str:
        return f"{guidance}\n\n{detail}" if guidance else detail

    try:
        await run_in_threadpool(_require_photo_consent, consent, current_user, db)
        image_bytes, content_type = await _read_and_validate_image(file)
        _reserve_ai(current_user.id, "image")
        result = await analyze_medical_image(
            image_bytes=image_bytes,
            content_type=content_type,
            symptoms=symptoms,
            language=language,
        )
        if guidance:
            result["emergency_warning_signs"] = [guidance, *result["emergency_warning_signs"]]
            result["emergency_warning"] = " ".join(result["emergency_warning_signs"])
        return ImageAnalysisResponse(**result)
    except HTTPException as exc:
        exc.detail = with_guidance(exc.detail)
        raise
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=with_guidance(exc.message),
        ) from exc


INDUSTRIAL_UNAVAILABLE = "The industrial inspection demo is not included in this deployment."


def _ensure_ml_path() -> None:
    repo_root = str(Path(__file__).resolve().parents[2])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)


@app.get("/api/industrial-defect/status", response_model=IndustrialDefectStatusResponse)
def industrial_defect_status(_: User = Depends(get_current_user)):
    _ensure_ml_path()
    try:
        from ml.industrial_defect.inference import check_inference_readiness
    except ImportError:
        return IndustrialDefectStatusResponse(
            available=False,
            dependencies_installed=False,
            checkpoint_loaded=False,
            model_architecture="UNetPyTorch (KolektorSDD2, 144x400)",
            note=INDUSTRIAL_UNAVAILABLE,
        )

    status_info = check_inference_readiness(settings.INDUSTRIAL_DEFECT_CHECKPOINT or None)
    return IndustrialDefectStatusResponse(**status_info)


@app.post("/api/industrial-defect/predict", response_model=IndustrialDefectResponse)
async def industrial_defect_predict(
    request: Request,
    file: UploadFile = File(...),
    threshold: float = Form(0.5),
    _: User = Depends(get_current_user),
):
    verify_csrf_origin(request)
    enforce([(f"upload:{_.id}", 10, MINUTE)])
    image_bytes, _ = await _read_and_validate_image(file)

    _ensure_ml_path()
    try:
        from ml.industrial_defect.inference import (
            CheckpointNotFoundError,
            IndustrialDefectError,
            resolve_checkpoint_path,
            run_defect_segmentation,
        )
    except ImportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=INDUSTRIAL_UNAVAILABLE,
        ) from exc

    ckpt_path = resolve_checkpoint_path(settings.INDUSTRIAL_DEFECT_CHECKPOINT or None)
    if ckpt_path is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "No trained industrial defect checkpoint (.pt) is available in "
                "ml/industrial_defect/checkpoints/. Train the model first or configure "
                "INDUSTRIAL_DEFECT_CHECKPOINT."
            ),
        )

    try:
        result = run_defect_segmentation(
            image_bytes=image_bytes,
            checkpoint_path=ckpt_path,
            threshold=threshold,
        )
        return IndustrialDefectResponse(**result)
    except CheckpointNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except IndustrialDefectError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
