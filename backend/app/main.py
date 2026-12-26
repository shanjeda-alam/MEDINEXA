from contextlib import asynccontextmanager
from pathlib import Path
import sys

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy import inspect
from sqlalchemy.orm import Session, joinedload

from app.ai_service import (
    AIServiceError,
    analyze_medical_image,
    detect_emergency,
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
from app.database import Base, engine, get_db
from app.hospital_service import (
    HospitalServiceError,
    geocode_place_osm,
    search_nearby_hospitals_osm,
)
from app.models import BloodRequest, ChatHistory, PatientProfile, User
from app.schemas import (
    AuthResponse,
    BloodBankResponse,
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
    SupabaseSessionRequest,
    UserOut,
    VisionStatusResponse,
)
from app.security import (
    create_access_token,
    get_current_user,
    get_or_create_user_from_supabase,
    hash_password,
    verify_csrf_origin,
    verify_password,
    verify_supabase_access_token,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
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
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Doctor SphareAi API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip().rstrip("/") for o in settings.FRONTEND_ORIGIN.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


def _set_session_cookie(response: Response, token: str, remember_me: bool = False) -> None:
    max_age = (
        settings.JWT_EXPIRE_MINUTES * 60
        if remember_me
        else 60 * 60 * 24  # 24 hours for standard session
    )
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
        return {"status": "ok", "database": "connected", "service": "Doctor SphareAi API"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {exc}",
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
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)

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
    db.flush()

    profile = PatientProfile(user_id=user.id)
    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    _set_session_cookie(response, token, remember_me=False)

    return AuthResponse(
        message="Account created successfully.",
        user=UserOut.model_validate(user),
    )


@app.post("/api/auth/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)

    normalized_email = payload.email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    expires_minutes = settings.JWT_EXPIRE_MINUTES if payload.remember_me else 60 * 24
    token = create_access_token(user.id, user.email, expires_minutes=expires_minutes)
    _set_session_cookie(response, token, remember_me=payload.remember_me)

    return AuthResponse(
        message="Logged in successfully.",
        user=UserOut.model_validate(user),
    )


@app.post("/api/auth/supabase-session", response_model=AuthResponse)
def exchange_supabase_session(
    payload: SupabaseSessionRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    supa_info = verify_supabase_access_token(payload.access_token)
    user = get_or_create_user_from_supabase(
        db,
        email=supa_info["email"],
        full_name=supa_info["full_name"],
    )
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == user.id)
        .first()
    )
    expires_minutes = settings.JWT_EXPIRE_MINUTES if payload.remember_me else 60 * 24
    token = create_access_token(user.id, user.email, expires_minutes=expires_minutes)
    _set_session_cookie(response, token, remember_me=payload.remember_me)
    return AuthResponse(
        message="Authenticated via Supabase.",
        user=UserOut.model_validate(user),
    )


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
def logout(request: Request, response: Response):
    verify_csrf_origin(request)
    response.delete_cookie(
        key=settings.COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
    )
    return {"message": "Logged out successfully."}


@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_assistant(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)

    try:
        reply_text, mode, emergency_notice, suggested_route = await generate_assistant_reply(
            payload.message
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc

    user_msg = ChatHistory(
        patient_id=current_user.id,
        sender="user",
        message=payload.message,
    )
    assistant_msg = ChatHistory(
        patient_id=current_user.id,
        sender="assistant",
        message=reply_text,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        user_message=ChatMessageOut.model_validate(user_msg),
        assistant_message=ChatMessageOut.model_validate(assistant_msg),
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
        .order_by(ChatHistory.created_at.asc(), ChatHistory.id.asc())
        .limit(100)
        .all()
    )
    return [ChatMessageOut.model_validate(m) for m in messages]


@app.post("/api/hospitals/nearby", response_model=NearbyHospitalsResponse)
async def get_nearby_hospitals(
    payload: NearbyHospitalsRequest,
    request: Request,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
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
    q: str = "",
    _: User = Depends(get_current_user),
):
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


async def _read_and_validate_image(file: UploadFile) -> tuple[bytes, str]:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload a JPEG, PNG, or WebP file.",
        )

    image_bytes = await file.read()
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
    return image_bytes, file.content_type


@app.get("/api/chat/capabilities")
def get_chat_capabilities(_: User = Depends(get_current_user)):
    vision_ok, vision_info = is_vision_model_configured()
    return {
        "text_model": settings.GROQ_MODEL,
        "vision_enabled": vision_ok,
        "vision_model": vision_info if vision_ok else None,
        "vision_note": (
            None
            if vision_ok
            else f"Current text model ({settings.GROQ_MODEL}) does not support image analysis. {vision_info}"
        ),
        "max_image_bytes": MAX_IMAGE_BYTES,
        "allowed_image_types": sorted(ALLOWED_IMAGE_TYPES),
    }


@app.post("/api/chat/image", response_model=ChatResponse)
async def chat_with_image(
    request: Request,
    file: UploadFile = File(...),
    message: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_csrf_origin(request)
    image_bytes, content_type = await _read_and_validate_image(file)

    try:
        result = await analyze_medical_image(
            image_bytes=image_bytes,
            content_type=content_type,
            symptoms=message,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc

    safe_name = (file.filename or "uploaded-image").strip()[:120]
    cleaned_note = message.strip()
    user_summary = (
        f"[Image attached: {safe_name}]\n{cleaned_note}"
        if cleaned_note
        else f"[Image attached: {safe_name}] Please share preliminary visual observations."
    )
    reply_text = format_image_analysis_markdown(result)

    user_msg = ChatHistory(
        patient_id=current_user.id,
        sender="user",
        message=user_summary,
    )
    assistant_msg = ChatHistory(
        patient_id=current_user.id,
        sender="assistant",
        message=reply_text,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        user_message=ChatMessageOut.model_validate(user_msg),
        assistant_message=ChatMessageOut.model_validate(assistant_msg),
        mode=f"groq-vision:{result['model']}",
        emergency_notice=bool(result.get("emergency_warning") or detect_emergency(cleaned_note)),
        suggested_route=None,
    )


@app.get("/api/image-analysis/status", response_model=VisionStatusResponse)
def image_analysis_status(_: User = Depends(get_current_user)):
    vision_ok, vision_info = is_vision_model_configured()
    return VisionStatusResponse(
        vision_enabled=vision_ok,
        text_model=settings.GROQ_MODEL,
        vision_model=vision_info if vision_ok else None,
        note=(
            None
            if vision_ok
            else f"Current text model ({settings.GROQ_MODEL}) does not support image analysis. {vision_info}"
        ),
    )


@app.post("/api/image-analysis", response_model=ImageAnalysisResponse)
async def image_analysis(
    request: Request,
    file: UploadFile = File(...),
    symptoms: str = Form(""),
    _: User = Depends(get_current_user),
):
    verify_csrf_origin(request)
    image_bytes, content_type = await _read_and_validate_image(file)

    try:
        result = await analyze_medical_image(
            image_bytes=image_bytes,
            content_type=content_type,
            symptoms=symptoms,
        )
        return ImageAnalysisResponse(**result)
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


def _ensure_ml_path() -> None:
    repo_root = str(Path(__file__).resolve().parents[2])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)


@app.get("/api/industrial-defect/status", response_model=IndustrialDefectStatusResponse)
def industrial_defect_status(_: User = Depends(get_current_user)):
    _ensure_ml_path()
    from ml.industrial_defect.inference import check_inference_readiness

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
    image_bytes, _ = await _read_and_validate_image(file)

    _ensure_ml_path()
    from ml.industrial_defect.inference import (
        CheckpointNotFoundError,
        IndustrialDefectError,
        resolve_checkpoint_path,
        run_defect_segmentation,
    )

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
