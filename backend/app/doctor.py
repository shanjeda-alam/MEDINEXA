"""Doctor registration, and the dashboard of verified doctors.

An applicant stays a patient until an admin approves them. Nothing here can change a role
or a status to 'approved'. Every dashboard route checks the role AND the approval again.
"""

import re
from datetime import date, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.booking import ACTIVE, DHAKA, booking_open, notify, place_changed, send_later
from app.config import settings
from app.database import ReleasingRoute, get_db, release
from app.document_store import KINDS, encrypt
from app.image_safety import UnsafeImageError, sanitize_upload
from app.models import Appointment, Availability, DoctorDocument, DoctorProfile, Notification, TimeOff, User
from app.rate_limit import DAY, HOUR, MINUTE, enforce
from app.schemas import MessageResponse
from app.security import get_current_user, utc_now, verify_csrf_origin

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

# The same list is in frontend/src/lib/doctor.js. A test compares them.
SPECIALIZATIONS = (
    "General Practice", "Internal Medicine", "Cardiology", "Chest Medicine", "Dentistry", "Dermatology",
    "Diabetes and Endocrinology", "Ear, Nose and Throat", "Emergency Medicine", "Eye Care", "Gastroenterology",
    "General Surgery", "Gynecology and Obstetrics", "Hematology", "Kidney Medicine", "Liver Medicine",
    "Neurology", "Neurosurgery", "Oncology", "Orthopedics", "Pediatrics", "Physical Medicine",
    "Plastic Surgery", "Psychiatry", "Radiology", "Rheumatology", "Urology", "Anesthesiology", "Pathology",
    "Public Health",
)
# Facts an admin checked. A verified doctor can only propose changes to these.
REVIEWED_FIELDS = ("full_name", "specialization", "qualifications", "experience_years", "workplace")

router = APIRouter(prefix="/api", route_class=ReleasingRoute)


# --- Input ---
def _clean(value: str) -> str:
    return re.sub(r"[ \t]+", " ", value).strip()


def _required(value: str, shortest: int) -> str:
    value = _clean(value)
    if len(value) < shortest:
        raise ValueError("Please fill in every required field.")
    if re.search(r"[<>\x00-\x08\x0b-\x1f\x7f]", value):
        raise ValueError("Please remove special characters such as < and >.")
    return value


class ContactDetails(BaseModel):
    phone: str = Field(..., max_length=30)
    workplace_address: str = Field(..., max_length=500)
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("phone")
    @classmethod
    def bangladesh_mobile(cls, v: str) -> str:
        digits = re.sub(r"[\s()-]", "", v)
        match = re.fullmatch(r"(?:\+?880|0)(1[3-9][0-9]{8})", digits)
        if not match:
            raise ValueError("Please enter a valid Bangladesh mobile number, for example 01712345678.")
        return f"+880{match[1]}"

    @field_validator("workplace_address")
    @classmethod
    def has_address(cls, v: str) -> str:
        return _required(v, 5)

    @field_validator("bio")
    @classmethod
    def clean_bio(cls, v: str | None) -> str | None:
        return _required(v, 1) if v and v.strip() else None


class ReviewedDetails(BaseModel):
    full_name: str = Field(..., max_length=150)
    specialization: str = Field(..., max_length=100)
    qualifications: str = Field(..., max_length=500)
    experience_years: int = Field(..., ge=0, le=70)
    workplace: str = Field(..., max_length=255)

    @field_validator("full_name", "qualifications", "workplace")
    @classmethod
    def has_text(cls, v: str) -> str:
        return _required(v, 3)

    @field_validator("specialization")
    @classmethod
    def known_specialization(cls, v: str) -> str:
        if v not in SPECIALIZATIONS:
            raise ValueError("Please choose a specialization from the list.")
        return v


class ApplicationDetails(ReviewedDetails, ContactDetails):
    bmdc_type: Literal["medical", "dental"]
    bmdc_number: str = Field(..., max_length=20)

    @field_validator("bmdc_number")
    @classmethod
    def normal_bmdc(cls, v: str) -> str:
        # "A-012345", "A 12345" and "12345" are the same registration.
        match = re.fullmatch(r"[A-Za-z]?[\s-]*0*([1-9][0-9]{0,6})", v.strip())
        if not match:
            raise ValueError("Please enter a valid BMDC registration number.")
        return match[1]


class SubmitRequest(BaseModel):
    truthful: Literal[True]
    consent: Literal[True]


class Hours(BaseModel):
    weekday: int = Field(..., ge=0, le=6)
    start_time: time
    end_time: time
    slot_minutes: Literal[10, 15, 20, 30, 45, 60]

    @model_validator(mode="after")
    def fits(self):
        if self.start_time.tzinfo or self.end_time.tzinfo or self.start_time.second or self.end_time.second:
            raise ValueError("Please enter a valid time.")
        if _minutes(self.end_time) - _minutes(self.start_time) < self.slot_minutes:
            raise ValueError("The end time must be after the start time, with room for at least one visit.")
        return self


class WeeklyHours(BaseModel):
    hours: list[Hours] = Field(..., max_length=28)

    @model_validator(mode="after")
    def no_overlap(self):
        rows = sorted(self.hours, key=lambda h: (h.weekday, h.start_time))
        for a, b in zip(rows, rows[1:]):
            if a.weekday == b.weekday and b.start_time < a.end_time:
                raise ValueError("Two time ranges on the same day overlap.")
        return self


class TimeOffRequest(BaseModel):
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def sensible(self):
        today = datetime.now(DHAKA).date()
        if self.end_date < self.start_date or self.start_date < today:
            raise ValueError("Choose dates from today onward, with the last day after the first.")
        if self.end_date > today + timedelta(days=730):
            raise ValueError("Time off can be planned up to two years ahead.")
        return self


def _minutes(value: time) -> int:
    return value.hour * 60 + value.minute


# --- Who may do what ---
def changing_user(request: Request, user: User = Depends(get_current_user)) -> User:
    verify_csrf_origin(request)
    enforce([(f"doctor-write:{user.id}", 60, MINUTE)])
    return user


def get_verified_doctor(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """The role alone is not enough: the approval itself is read again on every request."""
    approved = user.role == "doctor" and db.query(
        db.query(DoctorProfile).filter(
            DoctorProfile.user_id == user.id, DoctorProfile.status == "approved"
        ).exists()
    ).scalar()
    release(db)
    if not approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only verified doctors can use this page."
        )
    return user


def changing_doctor(request: Request, doctor: User = Depends(get_verified_doctor)) -> User:
    verify_csrf_origin(request)
    enforce([(f"doctor-write:{doctor.id}", 60, MINUTE)])
    return doctor


def locked_profile(db: Session, user_id: int) -> DoctorProfile | None:
    return (
        db.query(DoctorProfile).filter(DoctorProfile.user_id == user_id)
        .populate_existing().with_for_update().first()
    )


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def profile_out(p: DoctorProfile) -> dict:
    return {
        "status": p.status, "version": p.version, "full_name": p.full_name, "phone": p.phone,
        "bmdc_type": p.bmdc_type, "bmdc_number": p.bmdc_number, "specialization": p.specialization,
        "qualifications": p.qualifications, "experience_years": p.experience_years, "workplace": p.workplace,
        "workplace_address": p.workplace_address, "bio": p.bio, "submitted_at": p.submitted_at,
        "reviewed_at": p.reviewed_at, "decision_reason": p.decision_reason, "pending_changes": p.pending_changes,
        "accepting_bookings": p.accepting_bookings, "bookings_blocked": p.bookings_blocked_at is not None, "consultation_fee": p.consultation_fee,
        "bookings_blocked_reason": p.bookings_blocked_reason,
    }


def documents_out(db: Session, user_id: int) -> list[dict]:
    rows = db.query(DoctorDocument.id, DoctorDocument.kind, DoctorDocument.size, DoctorDocument.uploaded_at)
    return [r._asdict() for r in rows.filter(DoctorDocument.user_id == user_id).order_by(DoctorDocument.kind)]


# --- Application ---
def _registration_open(user: User) -> None:
    if not settings.doctor_registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Doctor registration is not open right now. Please try again later.",
        )
    if user.role == "admin":
        raise _conflict("Admins cannot register as doctors. Please use a separate account.")


def _editable(profile: DoctorProfile | None) -> None:
    if profile and profile.status in ("pending", "approved"):
        raise _conflict("This application cannot be changed while it is being reviewed or after it is approved.")


def _bmdc_taken(db: Session, profile_id: int | None, kind: str, number: str) -> bool:
    return db.query(DoctorProfile.id).filter(
        DoctorProfile.bmdc_type == kind, DoctorProfile.bmdc_number == number,
        DoctorProfile.status.in_(("pending", "approved")), DoctorProfile.id != (profile_id or 0),
    ).first() is not None


BMDC_TAKEN = "This BMDC number is already registered here. If it is yours, please contact support."


def _application(db: Session, user: User) -> dict:
    profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == user.id).first()
    return {
        "registration_open": settings.doctor_registration_enabled and user.role != "admin",
        "profile": profile_out(profile) if profile else None,
        "documents": documents_out(db, user.id),
        "required_documents": list(KINDS),
    }


@router.get("/doctor/application")
def get_application(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _application(db, user)


@router.put("/doctor/application")
def save_application(
    payload: ApplicationDetails, user: User = Depends(changing_user), db: Session = Depends(get_db)
):
    _registration_open(user)
    enforce([(f"doctor-apply:{user.id}", 30, HOUR)])
    profile = locked_profile(db, user.id)
    _editable(profile)
    if _bmdc_taken(db, profile.id if profile else None, payload.bmdc_type, payload.bmdc_number):
        raise _conflict(BMDC_TAKEN)
    if profile is None:
        profile = DoctorProfile(user_id=user.id, status="draft", version=1)
        db.add(profile)
    else:
        profile.version += 1
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    profile.status, profile.updated_at = "draft", utc_now()
    try:
        db.commit()
    except IntegrityError as exc:  # the same person pressed save twice at once
        db.rollback()
        raise _conflict("Please try again.") from exc
    return _application(db, user)


@router.post("/doctor/documents")
async def upload_document(
    kind: Literal["bmdc_certificate", "degree", "identity"] = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(changing_user),
    db: Session = Depends(get_db),
):
    _registration_open(user)
    enforce([(f"doctor-doc:{user.id}", 20, HOUR), (f"doctor-doc-day:{user.id}", 40, DAY)])
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image file exceeds the 5 MB size limit.")
    try:
        # Opened and drawn again, so nothing hidden in the file survives. The file name is not kept.
        clean = await sanitize_upload(data)
    except UnsafeImageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return await run_in_threadpool(_store_document, db, user, kind, clean)


def _store_document(db: Session, user: User, kind: str, clean: bytes) -> dict:
    profile = locked_profile(db, user.id)
    if profile is None:
        raise _conflict("Please save your details first.")
    _editable(profile)
    db.query(DoctorDocument).filter(DoctorDocument.user_id == user.id, DoctorDocument.kind == kind).delete()
    db.add(DoctorDocument(user_id=user.id, kind=kind, encrypted=encrypt(clean, user.id, kind), size=len(clean)))
    profile.status, profile.version, profile.updated_at = "draft", profile.version + 1, utc_now()
    db.commit()
    return _application(db, user)


@router.post("/doctor/application/submit")
def submit_application(
    payload: SubmitRequest, request: Request, user: User = Depends(changing_user), db: Session = Depends(get_db)
):
    _registration_open(user)
    enforce([(f"doctor-submit:{user.id}", 5, DAY)])
    profile = locked_profile(db, user.id)
    if profile is None:
        raise _conflict("Please save your details first.")
    _editable(profile)
    have = {kind for (kind,) in db.query(DoctorDocument.kind).filter(DoctorDocument.user_id == user.id)}
    if have != set(KINDS):
        raise _conflict("Please upload all the required documents.")
    now = utc_now()
    profile.status, profile.submitted_at, profile.consent_at, profile.updated_at = "pending", now, now, now
    audit.record(db, "doctor.applied", actor=user, target_type="user", target_id=user.id, version=profile.version)
    notify(db, user.id, "doctor_applied")
    try:
        db.commit()
    except IntegrityError as exc:  # someone else submitted the same number first
        db.rollback()
        raise _conflict(BMDC_TAKEN) from exc
    return _application(db, user)


@router.post("/doctor/application/withdraw")
def withdraw_application(user: User = Depends(changing_user), db: Session = Depends(get_db)):
    profile = locked_profile(db, user.id)
    if profile is None or profile.status != "pending":
        raise _conflict("There is no application waiting for review.")
    profile.status, profile.updated_at = "draft", utc_now()
    audit.record(db, "doctor.withdrawn", actor=user, target_type="user", target_id=user.id)
    db.commit()
    return _application(db, user)


# --- Dashboard: verified doctors only ---
@router.get("/doctor/overview")
def doctor_overview(doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db)):
    profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == doctor.id).one()
    return {
        "profile": profile_out(profile),
        "weekly_hours": db.query(Availability).filter(Availability.doctor_id == doctor.id).count(),
        "unread": db.query(Notification).filter(
            Notification.user_id == doctor.id, Notification.read_at.is_(None)).count(),
        "booking_open": booking_open(db),
        "requests": db.query(Appointment).filter(
            Appointment.doctor_id == doctor.id, Appointment.status == "requested",
            Appointment.starts_at > func.now()).count(),
    }


@router.put("/doctor/contact")
def update_contact(
    payload: ContactDetails, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    profile = locked_profile(db, doctor.id)
    moved = profile.workplace_address != payload.workplace_address
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    profile.updated_at = utc_now()
    jobs = place_changed(db, doctor.id) if moved else []
    db.commit()
    send_later(background, *jobs)
    return profile_out(profile)


@router.put("/doctor/changes")
def request_changes(
    payload: ReviewedDetails, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)
):
    """Verified facts stay as they are until an admin approves the new ones."""
    enforce([(f"doctor-changes:{doctor.id}", 10, DAY)])
    profile = locked_profile(db, doctor.id)
    changes = {k: v for k, v in payload.model_dump().items() if getattr(profile, k) != v}
    if not changes:
        raise _conflict("Nothing was changed.")
    profile.pending_changes = changes
    profile.version, profile.updated_at = profile.version + 1, utc_now()
    audit.record(db, "doctor.changes_requested", actor=doctor, target_type="user", target_id=doctor.id,
                 fields=sorted(changes))
    db.commit()
    return profile_out(profile)


@router.delete("/doctor/changes")
def cancel_changes(doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)):
    profile = locked_profile(db, doctor.id)
    if profile.pending_changes is not None:
        profile.pending_changes = None
        profile.version, profile.updated_at = profile.version + 1, utc_now()
        audit.record(db, "doctor.changes_cancelled", actor=doctor, target_type="user", target_id=doctor.id)
        db.commit()
    return profile_out(profile)


def _schedule(db: Session, doctor_id: int) -> dict:
    today = datetime.now(DHAKA).date()
    return {
        "hours": [
            {"weekday": a.weekday, "start_time": f"{a.start_time:%H:%M}", "end_time": f"{a.end_time:%H:%M}",
             "slot_minutes": a.slot_minutes}
            for a in db.query(Availability).filter(Availability.doctor_id == doctor_id)
            .order_by(Availability.weekday, Availability.start_time)
        ],
        "time_off": [
            {"id": o.id, "start_date": o.start_date, "end_date": o.end_date}
            for o in db.query(TimeOff).filter(TimeOff.doctor_id == doctor_id, TimeOff.end_date >= today)
            .order_by(TimeOff.start_date)
        ],
        "visible_to_patients": booking_open(db) and db.query(DoctorProfile).filter(
            DoctorProfile.user_id == doctor_id, DoctorProfile.accepting_bookings.is_(True),
            DoctorProfile.bookings_blocked_at.is_(None)).count() > 0,
    }


@router.get("/doctor/schedule")
def get_schedule(doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db)):
    return _schedule(db, doctor.id)


@router.put("/doctor/schedule")
def save_schedule(payload: WeeklyHours, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)):
    locked_profile(db, doctor.id)  # two saves at once must not mix
    db.query(Availability).filter(Availability.doctor_id == doctor.id).delete()
    db.add_all(Availability(doctor_id=doctor.id, **h.model_dump()) for h in payload.hours)
    db.commit()
    return _schedule(db, doctor.id)


@router.post("/doctor/time-off", status_code=status.HTTP_201_CREATED)
def add_time_off(payload: TimeOffRequest, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)):
    locked_profile(db, doctor.id)
    rows = db.query(TimeOff).filter(TimeOff.doctor_id == doctor.id)
    if rows.filter(TimeOff.start_date <= payload.end_date, TimeOff.end_date >= payload.start_date).first():
        raise _conflict("These dates overlap time off you already added.")
    first = datetime.combine(payload.start_date, time(0), DHAKA)
    after = datetime.combine(payload.end_date + timedelta(days=1), time(0), DHAKA)
    if db.query(Appointment.id).filter(
        Appointment.doctor_id == doctor.id, Appointment.status.in_(ACTIVE), Appointment.starts_at > func.now(),
        Appointment.starts_at < after, Appointment.ends_at > first,
    ).first():
        raise _conflict("You have appointments on these dates. Please decline or cancel them first.")
    if rows.count() >= 100:
        raise _conflict("Please remove old time off before adding more.")
    db.add(TimeOff(doctor_id=doctor.id, **payload.model_dump()))
    db.commit()
    return _schedule(db, doctor.id)


@router.delete("/doctor/time-off/{time_off_id}")
def remove_time_off(time_off_id: int, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)):
    db.query(TimeOff).filter(TimeOff.id == time_off_id, TimeOff.doctor_id == doctor.id).delete()
    db.commit()
    return _schedule(db, doctor.id)


def export_data(db: Session, user_id: int) -> dict:
    """The doctor part of "Download my data"."""
    profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == user_id).first()
    if profile is None:
        return {}
    documents = [{k: d[k] for k in ("kind", "size", "uploaded_at")} for d in documents_out(db, user_id)]
    return {"doctor": {**profile_out(profile), "documents": documents, "schedule": _schedule(db, user_id)}}


# --- Notifications: each person sees only their own ---
NEWS_PAGE = 50


@router.get("/notifications")
def list_notifications(
    before: int | None = Query(None, ge=1, le=2**62), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    rows = db.query(Notification).filter(Notification.user_id == user.id)
    unread = rows.filter(Notification.read_at.is_(None)).with_entities(func.count()).scalar()
    if before:
        rows = rows.filter(Notification.id < before)
    found = (
        rows.outerjoin(Appointment, Appointment.id == Notification.appointment_id)
        .with_entities(Notification, Appointment.starts_at).order_by(Notification.id.desc()).limit(NEWS_PAGE + 1).all()
    )
    return {
        "unread": unread,
        "items": [
            {"id": n.id, "kind": n.kind, "read": n.read_at is not None, "created_at": n.created_at, "visit_at": visit_at}
            for n, visit_at in found[:NEWS_PAGE]
        ],
        "next_before": found[NEWS_PAGE - 1][0].id if len(found) > NEWS_PAGE else None,
    }


class ReadThese(BaseModel):
    """Only what the person has seen. Without it, everything."""

    ids: list[int] | None = Field(default=None, min_length=1, max_length=100)


@router.post("/notifications/read", response_model=MessageResponse)
def mark_notifications_read(
    payload: ReadThese | None = None, user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    rows = db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None))
    if payload and payload.ids:
        rows = rows.filter(Notification.id.in_(payload.ids))
    rows.update({Notification.read_at: utc_now()}, synchronize_session=False)
    db.commit()
    return MessageResponse(
        message="The notification is marked as read." if payload and payload.ids else "All notifications are marked as read.")
