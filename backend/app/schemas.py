from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


VALID_BLOOD_GROUPS = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}


def _check_password_bytes(value: str) -> str:
    # bcrypt accepts at most 72 bytes; Bangla characters use 3 bytes each.
    if len(value.encode("utf-8")) > 72:
        raise ValueError(
            "Password is too long. Use up to 72 English characters, or about 24 Bangla characters."
        )
    return value


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        return _check_password_bytes(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False


Language = Literal["en", "bn"]


class AuthOptionsResponse(BaseModel):
    email_enabled: bool
    doctor_registration: bool
    doctor_listings: bool
    booking: bool
    blood: bool
    records: bool
    lab_ai: bool
    prescriptions: bool
    # off, demo (simulated), sandbox (the gateway's test system) or live
    payments: str
    ai_provider: str = "Groq"  # shown wherever a patient agrees to send something


class EmailRequest(BaseModel):
    email: EmailStr
    language: Language = "en"


class LanguageRequest(BaseModel):
    language: Language = "en"


class TokenRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=200)


class ResetPasswordRequest(TokenRequest):
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        return _check_password_bytes(v)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        return _check_password_bytes(v)


class DeleteAccountRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


class MessageResponse(BaseModel):
    message: str


class PatientProfileOut(BaseModel):
    blood_group: str | None = None
    division: str | None = None
    district: str | None = None
    area: str | None = None
    date_of_birth: date | None = None

    model_config = {"from_attributes": True}


class PatientProfileUpdate(BaseModel):
    blood_group: str | None = None
    division: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    area: str | None = Field(default=None, max_length=120)
    date_of_birth: date | None = None

    @field_validator("blood_group")
    @classmethod
    def validate_blood_group(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        upper = v.strip().upper()
        if upper not in VALID_BLOOD_GROUPS:
            raise ValueError("Blood group must be one of A+, A-, B+, B-, AB+, AB-, O+, O-.")
        return upper

    @field_validator("date_of_birth")
    @classmethod
    def validate_date_of_birth(cls, v: date | None) -> date | None:
        if v is not None and (v > date.today() or v.year < 1900):
            raise ValueError("Please enter a valid date of birth.")
        return v


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    email_verified: bool = False
    role: Literal["patient", "doctor", "admin"] = "patient"
    doctor_status: str | None = None
    created_at: datetime
    profile: PatientProfileOut | None = None

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    message: str
    user: UserOut


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: Language = "en"

    @field_validator("message")
    @classmethod
    def clean_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class ChatMessageOut(BaseModel):
    id: int
    sender: str
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    mode: str
    emergency_notice: bool = False
    suggested_route: str | None = None


class ChamberOut(BaseModel):
    chamber: str | None = None
    address: str | None = None
    visiting_hours: str | None = None
    phone: str | None = None


class DoctorOut(BaseModel):
    id: int
    external_key: str | None = None
    name: str
    bmdc_reg: str | None = None
    qualifications: str | None = None
    experience: str | None = None
    specialization: str | None = None
    categories: list[str] = Field(default_factory=list)
    designation: str | None = None
    hospital: str | None = None
    chamber: str | None = None
    address: str | None = None
    location: str | None = None
    visiting_hours: str | None = None
    phone: str | None = None
    chambers: list[ChamberOut] = Field(default_factory=list)
    hospital_ids: list[str] = Field(default_factory=list)
    profile_url: str | None = None
    source_url: str | None = None
    image_url: str | None = None
    last_verified: str | None = None


class DoctorsResponse(BaseModel):
    items: list[DoctorOut]
    total: int
    page: int = 1
    page_size: int = 50
    total_pages: int = 1
    branches: list[str]
    specializations: list[str]
    source_url: str
    source_note: str


class DhakaHospitalOption(BaseModel):
    id: str
    name: str
    area: str | None = None
    doctor_count: int


class DhakaHospitalOut(BaseModel):
    id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    address: str | None = None
    area: str | None = None
    district: str = "Dhaka"
    hospital_type: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    phone: str | None = None
    website: str | None = None
    source_url: str | None = None
    last_verified: str | None = None
    doctor_count: int = 0
    imported_doctor_count: int = 0


class DhakaDoctorOut(DoctorOut):
    appointment_url: str | None = None


class DhakaDirectoryResponse(BaseModel):
    hospitals: list[DhakaHospitalOut]
    total_hospitals: int
    page: int
    page_size: int
    total_pages: int
    doctors: list[DhakaDoctorOut]
    total_doctors: int
    doctor_page: int = 1
    doctor_page_size: int = 12
    doctor_total_pages: int = 1
    hospital_options: list[DhakaHospitalOption]
    areas: list[str]
    categories: list[str] = Field(default_factory=list)
    specializations: list[str]


class HospitalsListResponse(BaseModel):
    items: list[DhakaHospitalOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    areas: list[str]
    categories: list[str]


class HospitalDetailResponse(BaseModel):
    hospital: DhakaHospitalOut
    doctors: list[DhakaDoctorOut]
    imported_doctor_count: int


class DonorOut(BaseModel):
    id: int
    name: str
    blood_group: str
    division: str
    district: str
    area: str | None = None
    available: bool
    last_donation_date: str | None = None
    is_verified: bool = False
    is_demo: bool = True
    contact_authorized: bool = False
    contact: str | None = None


class BloodBankResponse(BaseModel):
    items: list[DonorOut]
    total: int
    blood_groups: list[str]
    divisions: dict[str, list[str]]
    note: str


class BloodRequestCreate(BaseModel):
    blood_group: str
    units_needed: int = Field(..., ge=1, le=20)
    hospital: str = Field(..., min_length=2, max_length=200)
    division: str = Field(..., min_length=2, max_length=100)
    district: str = Field(..., min_length=2, max_length=100)
    area: str | None = Field(default=None, max_length=150)

    @field_validator("blood_group")
    @classmethod
    def check_blood_group(cls, v: str) -> str:
        upper = v.strip().upper()
        if upper not in VALID_BLOOD_GROUPS:
            raise ValueError("Blood group must be one of A+, A-, B+, B-, AB+, AB-, O+, O-.")
        return upper


class BloodRequestOut(BaseModel):
    id: int
    blood_group: str | None = None
    units_needed: int | None = None
    hospital: str | None = None
    division: str | None = None
    district: str | None = None
    area: str | None = None
    status: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ImageAnalysisResponse(BaseModel):
    summary: str
    observations: list[str]
    possible_explanations: list[str] = []
    urgency_level: str = ""
    suggested_specialist: str = ""
    follow_up_questions: list[str] = Field(default_factory=list)
    uncertainty: str
    limitations: list[str]
    first_aid_guidance: list[str] = []
    recommended_next_steps: list[str]
    emergency_warning_signs: list[str] = Field(default_factory=list)
    emergency_warning: str | None = None
    disclaimer: str
    model: str


class VisionStatusResponse(BaseModel):
    vision_enabled: bool
    text_model: str
    vision_model: str | None = None
    note: str | None = None


class NearbyHospitalsRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    radius_km: int = Field(default=5)

    @field_validator("radius_km")
    @classmethod
    def validate_radius(cls, v: int) -> int:
        if v not in (5, 10, 20):
            raise ValueError("Search radius must be 5, 10, or 20 km.")
        return v


class NearbyHospitalOut(BaseModel):
    id: str
    name: str
    latitude: float
    longitude: float
    address: str | None = None
    phone: str | None = None
    website: str | None = None
    facility_type: str = "hospital"
    hospital_type: str | None = None
    departments: list[str] | None = None
    distance_meters: float
    source: str = "OpenStreetMap"
    last_updated: str | None = None
    osm_url: str
    directions_url: str
    google_directions_url: str


class NearbyHospitalsResponse(BaseModel):
    hospitals: list[NearbyHospitalOut]
    radius_km: int
    provider: str = "OpenStreetMap"
    distance_note: str = "Straight-line distance from your selected coordinates (not driving distance)."


class GeocodeResultOut(BaseModel):
    label: str
    latitude: float
    longitude: float


class GeocodeResponse(BaseModel):
    results: list[GeocodeResultOut]


class IndustrialDefectStatusResponse(BaseModel):
    available: bool
    dependencies_installed: bool
    checkpoint_loaded: bool
    checkpoint_name: str | None = None
    model_architecture: str
    note: str | None = None


class IndustrialDefectResponse(BaseModel):
    defect_detected: bool
    defect_pixel_count: int
    total_pixels: int
    defect_area_percent: float
    max_probability: float
    threshold: float
    input_size: str
    original_size: str
    model_name: str
    checkpoint_name: str
    mask_image_base64: str
    overlay_image_base64: str
    disclaimer: str
