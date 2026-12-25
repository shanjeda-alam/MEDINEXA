"""Prescriptions. Only a verified doctor writes one, only for a patient they have seen here, with their password.

The app never suggests a medicine or a dose: every word is typed by the doctor. An issued prescription cannot be
changed, and the database refuses it too. A correction is a new one that points to the old one.
"""

import logging
from datetime import timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app import audit
from app.admin import PAGE_SIZE, _pages
from app.booking import email_job, is_verified, notify, now, send_later
from app.database import ReleasingRoute, get_db, release
from app.doctor import _required, changing_doctor, get_verified_doctor
from app.models import Appointment, DoctorProfile, Prescription, User
from app.pdf_safety import PdfBusyError, UnsafePdfError
from app.prescription_pdf import cannot_print, draw
from app.rate_limit import DAY, HOUR, check_password_attempts, enforce, record_password_failure
from app.record_store import RecordUnreadable, seal, seal_json, unseal, unseal_json
from app.records import PRIVATE, _conflict, _missing, service_open, unreadable
from app.security import get_current_user, verify_password

logger = logging.getLogger("medinexa.prescriptions")

AFTER_VISIT = timedelta(days=90)
CLOSED = "Prescriptions are not open right now."
NOT_FOUND = "Prescription not found."

router = APIRouter(prefix="/api/prescriptions", route_class=ReleasingRoute)
doctor_router = APIRouter(prefix="/api/doctor/prescriptions", route_class=ReleasingRoute)


def _printable(value: str, shortest: int) -> str:
    value = _required(value, shortest)
    if cannot_print(value):
        raise ValueError("Please use only Bangla and English letters, digits and common signs.")
    return value


class Medicine(BaseModel):
    name: str = Field(..., max_length=120)
    strength: str = Field(..., max_length=60)
    form: Literal["tablet", "capsule", "syrup", "drops", "injection", "inhaler", "cream", "ointment", "suppository", "other"]
    dose: str = Field(..., max_length=80)
    frequency: str = Field(..., max_length=80)
    duration: str = Field(..., max_length=60)
    meal: Literal["before", "after", "with", "any"]
    instructions: str | None = Field(default=None, max_length=300)

    @field_validator("name", "strength", "dose", "frequency", "duration")
    @classmethod
    def has_text(cls, v: str) -> str:
        return _printable(v, 1)

    @field_validator("instructions")
    @classmethod
    def clean(cls, v: str | None) -> str | None:
        return _printable(v, 1) if v and v.strip() else None


class Content(BaseModel):
    patient_name: str = Field(..., max_length=150)
    patient_age: int = Field(..., ge=0, le=120)
    # Months matter for a baby's dose.
    age_unit: Literal["years", "months"] = "years"
    medicines: list[Medicine] = Field(..., min_length=1, max_length=20)
    advice: str | None = Field(default=None, max_length=1000)
    checked: Literal[True]
    password: str = Field(..., max_length=128)

    @field_validator("patient_name")
    @classmethod
    def has_name(cls, v: str) -> str:
        return _printable(v, 2)

    @field_validator("advice")
    @classmethod
    def clean(cls, v: str | None) -> str | None:
        return _printable(v, 1) if v and v.strip() else None


class NewPrescription(Content):
    appointment_id: int


class Correction(Content):
    reason: str = Field(..., max_length=300)

    @field_validator("reason")
    @classmethod
    def has_reason(cls, v: str) -> str:
        return _printable(v, 3)


class Cancellation(BaseModel):
    reason: str = Field(..., max_length=300)
    password: str = Field(..., max_length=128)

    _reason = field_validator("reason")(classmethod(lambda cls, v: _printable(v, 3)))


# --- Showing ---
def _content(p: Prescription) -> dict:
    try:
        return unseal_json(p.content, "prescription", p.patient_id, p.id, "content")
    except RecordUnreadable as exc:
        raise unreadable() from exc


def _reason(p: Prescription) -> str | None:
    if p.closed_reason is None:
        return None
    try:
        return unseal(p.closed_reason, "prescription", p.patient_id, p.id, "reason").decode()
    except RecordUnreadable as exc:
        raise unreadable() from exc


def number(p: Prescription) -> str:
    return str(p.id)[:8].upper()


def _with_links(db: Session):
    """Each prescription with the number of the one that replaced it, and the doctor's standing today."""
    later = aliased(Prescription)
    return (
        db.query(Prescription, later.id, User, DoctorProfile)
        .outerjoin(later, later.replaces_id == Prescription.id)
        .outerjoin(User, User.id == Prescription.doctor_id)
        .outerjoin(DoctorProfile, DoctorProfile.user_id == Prescription.doctor_id)
    )


def _out(p: Prescription, replaced_by: UUID | None, doctor: User | None, profile: DoctorProfile | None) -> dict:
    return {
        "id": p.id, "number": number(p), "status": p.status, "issued_at": p.issued_at,
        "closed_at": p.closed_at, "closed_reason": _reason(p),
        "replaces": p.replaces_id, "replaced_by": replaced_by,
        "doctor_verified_now": is_verified(doctor, profile), **_content(p),
    }


def _page(db: Session, query, page: int) -> dict:
    total = query.count()
    rows = query.order_by(Prescription.issued_at.desc(), Prescription.id).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    release(db)
    return {"items": [_out(*row) for row in rows], "total": total, "page": page, "total_pages": _pages(total)}


# --- Patients: read and download only ---
@router.get("")
def my_prescriptions(
    page: int = Query(1, ge=1, le=1000), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    is_open = service_open(db, "prescriptions")
    return {"open": is_open, **_page(db, _with_links(db).filter(Prescription.patient_id == user.id), page)}


@router.get("/{prescription_id}/pdf")
def download(
    prescription_id: UUID, language: Literal["en", "bn"] = "en",
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    enforce([(f"rx-pdf:{user.id}", 30, HOUR), (f"rx-pdf-day:{user.id}", 100, DAY)])
    row = _with_links(db).filter(Prescription.id == prescription_id, Prescription.patient_id == user.id).first()
    if row is None:
        raise _missing(NOT_FOUND)
    shown = _out(*row)
    release(db)
    try:
        made = draw(shown, language, now())
    except (RuntimeError, UnsafePdfError, PdfBusyError) as exc:
        logger.error("Prescription PDF was not made: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503, detail="The PDF could not be made right now. Please read the prescription on this page.") from exc
    audit.record(db, "prescription.downloaded", actor=user, target_type="prescription", target_id=prescription_id)
    db.commit()
    return Response(made, media_type="application/pdf", headers={
        **PRIVATE, "Content-Disposition": f'attachment; filename="prescription-{shown["number"]}.pdf"'})


# --- Doctors ---
def _patients_seen(db: Session, doctor_id: int):
    """Visits that have begun. A request, or a visit still ahead, is not enough to prescribe."""
    return db.query(Appointment).join(User, User.id == Appointment.patient_id).filter(
        Appointment.doctor_id == doctor_id, Appointment.status.in_(("confirmed", "completed")),
        Appointment.starts_at <= now(), Appointment.starts_at > now() - AFTER_VISIT, User.suspended_at.is_(None))


@doctor_router.get("/visits")
def visits(doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db)):
    rows = _patients_seen(db, doctor.id).order_by(Appointment.starts_at.desc()).limit(100)
    return [{"appointment_id": a.id, "starts_at": a.starts_at, "patient_name": a.shared_name} for a in rows]


@doctor_router.get("")
def written_by_me(
    page: int = Query(1, ge=1, le=1000), doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db),
):
    is_open = service_open(db, "prescriptions")
    return {"open": is_open, **_page(db, _with_links(db).filter(Prescription.doctor_id == doctor.id), page)}


def _sign(request: Request, doctor: User, password: str) -> None:
    """The password again, so an open computer cannot be used to prescribe. Wrong tries are limited."""
    check_password_attempts(request, doctor.email)
    if not verify_password(password, doctor.password_hash):
        record_password_failure(request, doctor.email)
        raise HTTPException(status_code=400, detail="Your password is not correct.")


def _hold(db: Session, doctor_id: int, patient_id: int | None) -> tuple[User | None, DoctorProfile]:
    """Accounts by number, then the doctor's profile: the same order as for appointments."""
    people = {u.id: u for u in db.query(User).filter(User.id.in_({doctor_id, patient_id} - {None})).order_by(User.id)
              .populate_existing().with_for_update(read=True)}
    profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == doctor_id).populate_existing().with_for_update(read=True).first()
    if not is_verified(people.get(doctor_id), profile):
        raise HTTPException(status_code=403, detail="Only verified doctors can use this page.")
    return people.get(patient_id), profile


def _new(patient_id: int, doctor: User, profile: DoctorProfile, payload: Content, appointment_id, replaces: UUID | None) -> Prescription:
    p = Prescription(id=uuid4(), patient_id=patient_id, doctor_id=doctor.id, appointment_id=appointment_id,
                     replaces_id=replaces, status="active", issued_at=now())
    # Copied at this moment, so later changes to the doctor's profile do not rewrite old prescriptions.
    p.content = seal_json({
        **payload.model_dump(mode="json", exclude={"checked", "password", "reason", "appointment_id"}),
        "doctor_name": profile.full_name, "qualifications": profile.qualifications, "specialization": profile.specialization,
        "bmdc_type": profile.bmdc_type, "bmdc_number": profile.bmdc_number, "workplace": profile.workplace,
        "workplace_address": profile.workplace_address,
    }, "prescription", patient_id, p.id, "content")
    return p


@doctor_router.post("", status_code=201)
def issue(
    payload: NewPrescription, request: Request, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    if not service_open(db, "prescriptions"):
        raise _conflict(CLOSED)
    enforce([(f"rx-write:{doctor.id}", 60, HOUR), (f"rx-write-day:{doctor.id}", 200, DAY)])
    _sign(request, doctor, payload.password)
    patient_id = db.query(Appointment.patient_id).filter(
        Appointment.id == payload.appointment_id, Appointment.doctor_id == doctor.id).scalar()
    patient, profile = _hold(db, doctor.id, patient_id)
    if patient is None or _patients_seen(db, doctor.id).filter(Appointment.id == payload.appointment_id).first() is None:
        raise _conflict("You can prescribe only for a patient whose visit with you has begun, up to 90 days after it.")
    p = _new(patient.id, doctor, profile, payload, payload.appointment_id, None)
    db.add(p)
    audit.record(db, "prescription.issued", actor=doctor, target_type="prescription", target_id=p.id)
    notify(db, patient.id, "prescription_issued")
    job = email_job(patient, "account_news")
    db.commit()
    send_later(background, job)
    return _out(p, None, doctor, profile)


def _own_active(db: Session, doctor_id: int, prescription_id: UUID) -> Prescription:
    p = db.query(Prescription).filter(
        Prescription.id == prescription_id, Prescription.doctor_id == doctor_id).populate_existing().with_for_update().first()
    if p is None:
        raise _missing(NOT_FOUND)
    if p.status != "active":
        raise _conflict("This prescription was already corrected or cancelled.")
    return p


def _close(p: Prescription, state: str, reason: str) -> None:
    p.status, p.closed_at = state, now()
    p.closed_reason = seal(reason.encode(), "prescription", p.patient_id, p.id, "reason")


def _patient_of(db: Session, doctor_id: int, prescription_id: UUID) -> int:
    found = db.query(Prescription.patient_id).filter(
        Prescription.id == prescription_id, Prescription.doctor_id == doctor_id).scalar()
    if found is None:
        raise _missing(NOT_FOUND)
    return found


@doctor_router.post("/{prescription_id}/correct", status_code=201)
def correct(
    prescription_id: UUID, payload: Correction, request: Request, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    """Works even while the service is closed: a mistake must always be correctable."""
    enforce([(f"rx-write:{doctor.id}", 60, HOUR), (f"rx-write-day:{doctor.id}", 200, DAY)])
    _sign(request, doctor, payload.password)
    patient, profile = _hold(db, doctor.id, _patient_of(db, doctor.id, prescription_id))
    old = _own_active(db, doctor.id, prescription_id)
    _close(old, "superseded", payload.reason)
    db.flush()
    p = _new(old.patient_id, doctor, profile, payload, old.appointment_id, old.id)
    db.add(p)
    audit.record(db, "prescription.corrected", actor=doctor, target_type="prescription", target_id=old.id, new=str(p.id))
    notify(db, old.patient_id, "prescription_corrected")
    job = email_job(patient, "account_news")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("This prescription was already corrected or cancelled.") from exc
    send_later(background, job)
    return _out(p, None, doctor, profile)


@doctor_router.post("/{prescription_id}/cancel")
def cancel(
    prescription_id: UUID, payload: Cancellation, request: Request, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    """Also works while the service is closed."""
    _sign(request, doctor, payload.password)
    patient, profile = _hold(db, doctor.id, _patient_of(db, doctor.id, prescription_id))
    p = _own_active(db, doctor.id, prescription_id)
    _close(p, "cancelled", payload.reason)
    audit.record(db, "prescription.cancelled", actor=doctor, target_type="prescription", target_id=p.id)
    notify(db, p.patient_id, "prescription_cancelled")
    job = email_job(patient, "account_news")
    db.commit()
    send_later(background, job)
    return _out(p, None, doctor, profile)


def export_data(db: Session, user_id: int) -> dict:
    """For "Download my data": received as a patient, and numbers of those written as a doctor."""
    received = _with_links(db).filter(Prescription.patient_id == user_id).order_by(Prescription.issued_at)
    written = db.query(Prescription).filter(Prescription.doctor_id == user_id).order_by(Prescription.issued_at)
    shown = []
    for row in received:
        try:
            shown.append(_out(*row))
        except HTTPException:  # the key is missing
            shown.append({"number": number(row[0]), "status": row[0].status, "issued_at": row[0].issued_at, "readable": False})
    return {
        "prescriptions": shown,
        "prescriptions_written": [{"number": number(p), "status": p.status, "issued_at": p.issued_at} for p in written],
    }
