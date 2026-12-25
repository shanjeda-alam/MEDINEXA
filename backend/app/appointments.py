"""Appointments: booking by patients, answers by doctors, oversight by admins.

Every change locks the people and the visit first, then checks again what is allowed.
"""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit, booking, payments
from app.admin import PAGE_SIZE, Reason, _like, _pages, changing_admin, get_admin
from app.booking import (
    ACTIVE, DHAKA, MAX_ACTIVE, MAX_MOVES, NOTICE, booking_open, close, email_job, free_slots, is_verified,
    lock_people, notify, send_later, takes_bookings, visible_doctors,
)
from app.database import ReleasingRoute, get_db
from app.doctor import SPECIALIZATIONS, ContactDetails, _required, changing_doctor, changing_user, get_verified_doctor, locked_profile
from app.models import Appointment, Availability, DoctorProfile, SiteSetting, User
from app.rate_limit import DAY, HOUR, MINUTE, enforce
from app.security import get_current_user, utc_now

patient_router = APIRouter(prefix="/api", route_class=ReleasingRoute)
doctor_router = APIRouter(prefix="/api/doctor", route_class=ReleasingRoute)
admin_router = APIRouter(
    prefix="/api/admin/appointments", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])

CLOSED = "Appointment booking is not open right now."
NOT_AVAILABLE = "This doctor is not taking appointments right now."
SLOT_TAKEN = "This time is no longer free. Please choose another."
CHANGED = "This appointment has changed since you opened it. Please check it again."


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


# --- Input ---
class NewAppointment(BaseModel):
    doctor_id: int
    starts_at: AwareDatetime
    shared_name: str = Field(..., max_length=150)
    contact_phone: str | None = Field(default=None, max_length=30)
    note: str | None = Field(default=None, max_length=500)
    # The price on the patient's screen.
    fee: int | None = None
    consent: Literal[True]

    @field_validator("shared_name")
    @classmethod
    def has_name(cls, v: str) -> str:
        return _required(v, 2)

    @field_validator("contact_phone")
    @classmethod
    def mobile(cls, v: str | None) -> str | None:
        return ContactDetails.bangladesh_mobile(v) if v and v.strip() else None

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: str | None) -> str | None:
        return _required(v, 1) if v and v.strip() else None


class Seen(BaseModel):
    """The version on the person's screen, so nobody answers something they have not read."""

    version: int


class Move(Seen):
    starts_at: AwareDatetime


class Closing(Reason):
    version: int


class PublicProfile(BaseModel):
    accepting: bool
    consent: bool = False


class Switch(BaseModel):
    open: bool


# --- Output ---
def _shown_status(a: Appointment) -> str:
    return "expired" if a.status == "requested" and a.starts_at <= booking.now() else a.status


def _may_change(a: Appointment) -> bool:
    if a.status == "requested":
        return a.starts_at > booking.now()
    return a.status == "confirmed" and a.starts_at > booking.now() + NOTICE


def _checked(profile: DoctorProfile | None) -> DoctorProfile | None:
    """Only verified details are used. After verification ends, the copy on the visit is shown instead."""
    return profile if profile and profile.status == "approved" else None


def _for_patient(a: Appointment, profile: DoctorProfile | None, paid: dict | None = None, paying: bool = False) -> dict:
    profile = _checked(profile)
    return {
        "id": a.id, "version": a.version, "doctor_id": a.doctor_id,
        "doctor_name": profile.full_name if profile else a.doctor_name,
        "specialization": profile.specialization if profile else None,
        "workplace": profile.workplace if profile else a.workplace,
        "workplace_address": profile.workplace_address if profile else a.workplace_address,
        "starts_at": a.starts_at, "ends_at": a.ends_at, "status": _shown_status(a),
        "reason": a.reason, "closed_by": a.closed_by,
        "shared_name": a.shared_name, "contact_phone": a.contact_phone, "note": a.note,
        "sharing": a.consent_withdrawn_at is None,
        "can_cancel": _may_change(a), "can_move": _may_change(a) and a.reschedules < MAX_MOVES,
        "fee": a.fee, "payment": paid, "can_pay": paying and payments.can_pay(a, paid["status"] if paid else None),
    }


def _for_doctor(a: Appointment, paid: dict | None = None) -> dict:
    """Only what the patient shared for this visit, and only while the visit stands."""
    shown = _shown_status(a)
    shared = a.consent_withdrawn_at is None and shown in ("requested", "confirmed", "completed")
    return {
        "id": a.id, "version": a.version, "starts_at": a.starts_at, "ends_at": a.ends_at, "status": shown,
        "patient_name": a.shared_name if shared else None,
        "contact_phone": a.contact_phone if shared else None,
        "note": a.note if shared else None,
        "reason": a.reason, "closed_by": a.closed_by, "moved": a.reschedules > 0,
        "can_complete": a.status == "confirmed" and a.starts_at <= booking.now(),
        "can_cancel": a.status == "confirmed" and a.starts_at > booking.now(),
        "fee": a.fee, "payment": paid,
    }


def _public(p: DoctorProfile) -> dict:
    """Exactly what the doctor agreed to show. No phone number or email."""
    return {
        "id": p.user_id, "full_name": p.full_name, "specialization": p.specialization,
        "qualifications": p.qualifications, "experience_years": p.experience_years, "workplace": p.workplace,
        "workplace_address": p.workplace_address, "bio": p.bio, "bmdc_type": p.bmdc_type,
        "bmdc_number": p.bmdc_number, "fee": p.consultation_fee,
    }


# --- Finding a doctor ---
def reading(user: User = Depends(get_current_user)) -> User:
    enforce([(f"booking-read:{user.id}", 120, MINUTE)])
    return user


@patient_router.get("/booking/doctors")
def list_doctors(
    q: str = Query("", max_length=100), specialization: str = Query("", max_length=100),
    page: int = Query(1, ge=1, le=10_000), user: User = Depends(reading), db: Session = Depends(get_db),
):
    if not booking_open(db):
        return {"booking_open": False, "items": [], "total": 0, "page": 1, "total_pages": 1, "specializations": []}
    query = visible_doctors(db).filter(DoctorProfile.user_id != user.id)
    known = {s for (s,) in query.with_entities(DoctorProfile.specialization).distinct()}
    if q.strip():
        term = _like(q.strip())
        query = query.filter(or_(*(c.ilike(term, escape="\\") for c in (
            DoctorProfile.full_name, DoctorProfile.workplace, DoctorProfile.workplace_address))))
    if specialization:
        query = query.filter(DoctorProfile.specialization == specialization)
    total = query.count()
    rows = query.order_by(DoctorProfile.full_name, DoctorProfile.id).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    return {
        "booking_open": True, "items": [_public(p) for p in rows], "total": total, "page": page,
        "total_pages": _pages(total), "specializations": [s for s in SPECIALIZATIONS if s in known],
    }


@patient_router.get("/booking/doctors/{doctor_id}")
def doctor_detail(
    doctor_id: int, moving: int | None = Query(None, ge=1),
    user: User = Depends(reading), db: Session = Depends(get_db),
):
    profile = visible_doctors(db).filter(DoctorProfile.user_id == doctor_id).first() if booking_open(db) else None
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_AVAILABLE)
    if moving is not None:  # the visit being moved does not block its own neighbours
        moving = db.query(Appointment.id).filter(
            Appointment.id == moving, Appointment.patient_id == user.id, Appointment.doctor_id == doctor_id).scalar()
    hours = db.query(Availability).filter(Availability.doctor_id == doctor_id).order_by(
        Availability.weekday, Availability.start_time)
    return {
        "doctor": _public(profile),
        "hours": [{"weekday": h.weekday, "start_time": f"{h.start_time:%H:%M}", "end_time": f"{h.end_time:%H:%M}"}
                  for h in hours],
        "slots": [start for start, _ in free_slots(db, doctor_id, moving=moving)],
    }


# --- Booking ---
def _slot_end(db: Session, doctor_id: int, starts_at, moving: int | None = None):
    """The end of this slot, or an error. Must run after lock_people."""
    day = starts_at.astimezone(DHAKA).date()
    for start, end in free_slots(db, doctor_id, only=day, moving=moving):
        if start == starts_at:
            return end
    raise _conflict(SLOT_TAKEN)


def _save(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as exc:  # the database's own rule, if the checks above ever miss something
        db.rollback()
        if "appointments_patient_overlap" in str(exc.orig):
            raise _conflict("You already have an appointment at this time.") from exc
        raise _conflict(SLOT_TAKEN) from exc


@patient_router.post("/appointments", status_code=status.HTTP_201_CREATED)
def book(
    payload: NewAppointment, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    enforce([(f"book:{user.id}", 10, HOUR), (f"book-day:{user.id}", 20, DAY)])
    if payload.doctor_id == user.id:
        raise _conflict("You cannot book an appointment with yourself.")
    booking.one_booking_at_a_time(db, user.id)
    patient, doctor, profile = lock_people(db, user.id, payload.doctor_id)
    if patient is None or patient.suspended_at:
        raise _conflict(NOT_AVAILABLE)
    if not patient.email_verified:
        raise _conflict("Please confirm your email address before you book.")
    if not booking_open(db):
        raise _conflict(CLOSED)
    if not takes_bookings(doctor, profile):
        raise _conflict(NOT_AVAILABLE)
    active = db.query(Appointment).filter(
        Appointment.patient_id == user.id, Appointment.status.in_(ACTIVE), Appointment.ends_at > booking.now()).all()
    if any(a.doctor_id == doctor.id for a in active):
        raise _conflict("You already have an open appointment with this doctor. You can move it to another time.")
    if len(active) >= MAX_ACTIVE:
        raise _conflict("You already have 5 open appointments. Please cancel one first.")
    if payload.fee != profile.consultation_fee:
        raise _conflict("The doctor's fee has changed. Please check it and send your request again.")
    ends_at = _slot_end(db, doctor.id, payload.starts_at)
    if any(a.starts_at < ends_at and payload.starts_at < a.ends_at for a in active):
        raise _conflict("You already have an appointment at this time.")
    row = Appointment(
        patient_id=user.id, doctor_id=doctor.id, starts_at=payload.starts_at, ends_at=ends_at, status="requested",
        shared_name=payload.shared_name, contact_phone=payload.contact_phone, note=payload.note,
        doctor_name=profile.full_name, workplace=profile.workplace, workplace_address=profile.workplace_address,
        consent_at=booking.now(), fee=profile.consultation_fee,
    )
    db.add(row)
    _save(db)
    audit.record(db, "appointment.requested", actor=user, target_type="appointment", target_id=row.id)
    notify(db, doctor.id, "appointment_requested", row.id)
    job = email_job(doctor, "appointment_request")
    db.commit()
    send_later(background, job)
    return _for_patient(row, profile)


@patient_router.get("/appointments")
def my_appointments(user: User = Depends(reading), db: Session = Depends(get_db)):
    rows = (
        db.query(Appointment, DoctorProfile).outerjoin(DoctorProfile, DoctorProfile.user_id == Appointment.doctor_id)
        .filter(Appointment.patient_id == user.id)
    )
    coming = (Appointment.status.in_(ACTIVE), Appointment.ends_at > booking.now())
    upcoming = rows.filter(*coming).order_by(Appointment.starts_at)
    previous = rows.filter(~(coming[0] & coming[1])).order_by(Appointment.starts_at.desc(), Appointment.id.desc()).limit(100)
    upcoming, previous = upcoming.all(), previous.all()
    paid, paying = payments.of_visits(db, [a for a, _ in upcoming + previous]), payments.is_open(db)
    return {
        "booking_open": booking_open(db), "payment_mode": payments.shown_mode(db),
        "upcoming": [_for_patient(a, p, paid.get(a.id), paying) for a, p in upcoming],
        "previous": [_for_patient(a, p, paid.get(a.id), paying) for a, p in previous],
    }


def _locked(db: Session, appointment_id: int, version: int | None, **owner):
    """The visit, if it belongs to this person, locked with both accounts. Others get 'not found'."""
    found = db.query(Appointment.patient_id, Appointment.doctor_id).filter_by(id=appointment_id, **owner).first()
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    patient, doctor, profile = lock_people(db, found.patient_id, found.doctor_id)
    row = (
        db.query(Appointment).filter_by(id=appointment_id, **owner).populate_existing().with_for_update().first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    if version is not None and row.version != version:
        raise _conflict(CHANGED)
    return row, patient, doctor, profile


TOO_LATE = "It is too late to change this appointment here. Please contact the hospital or clinic."


@patient_router.post("/appointments/{appointment_id}/cancel")
def cancel_mine(
    appointment_id: int, payload: Seen, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    row, _, doctor, profile = _locked(db, appointment_id, payload.version, patient_id=user.id)
    if not _may_change(row):
        raise _conflict(TOO_LATE)
    close(row, "cancelled", "patient")
    audit.record(db, "appointment.cancelled", actor=user, target_type="appointment", target_id=row.id)
    if doctor:
        notify(db, doctor.id, "appointment_cancelled", row.id)
    job = email_job(doctor, "appointment_update")
    db.commit()
    send_later(background, job)
    return _for_patient(row, profile)


@patient_router.post("/appointments/{appointment_id}/reschedule")
def move_mine(
    appointment_id: int, payload: Move, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """Moves the visit in one step. The doctor has to accept the new time."""
    enforce([(f"book:{user.id}", 10, HOUR), (f"book-day:{user.id}", 20, DAY)])
    booking.one_booking_at_a_time(db, user.id)
    row, _, doctor, profile = _locked(db, appointment_id, payload.version, patient_id=user.id)
    if not _may_change(row):
        raise _conflict(TOO_LATE)
    if row.reschedules >= MAX_MOVES:
        raise _conflict("This appointment was already moved 3 times. Please cancel it and book again.")
    if not booking_open(db):
        raise _conflict(CLOSED)
    if not takes_bookings(doctor, profile):
        raise _conflict(NOT_AVAILABLE)
    if payload.starts_at == row.starts_at:
        raise _conflict("Please choose a different time.")
    row.ends_at = _slot_end(db, doctor.id, payload.starts_at, moving=row.id)
    row.starts_at, row.status = payload.starts_at, "requested"
    row.reschedules, row.version, row.updated_at = row.reschedules + 1, row.version + 1, booking.now()
    row.reminded_at = None
    _save(db)
    audit.record(db, "appointment.moved", actor=user, target_type="appointment", target_id=row.id)
    notify(db, doctor.id, "appointment_moved", row.id)
    job = email_job(doctor, "appointment_request")
    db.commit()
    send_later(background, job)
    return _for_patient(row, profile)


@patient_router.post("/appointments/{appointment_id}/stop-sharing")
def stop_sharing(appointment_id: int, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """Withdraws consent for a past or closed visit, and erases what was shared."""
    row, _, _, profile = _locked(db, appointment_id, None, patient_id=user.id)
    if row.status in ACTIVE and row.ends_at > booking.now():
        raise _conflict("Please cancel the appointment first.")
    if row.consent_withdrawn_at is None:
        row.consent_withdrawn_at = row.updated_at = booking.now()
        row.shared_name = row.contact_phone = row.note = None
        audit.record(db, "appointment.sharing_stopped", actor=user, target_type="appointment", target_id=row.id)
        db.commit()
    return _for_patient(row, profile)


def export_data(db: Session, user_id: int) -> list[dict]:
    """The patient's own visits, for "Download my data"."""
    rows = (
        db.query(Appointment, DoctorProfile).outerjoin(DoctorProfile, DoctorProfile.user_id == Appointment.doctor_id)
        .filter(Appointment.patient_id == user_id).order_by(Appointment.id)
    )
    skip = {"version", "doctor_id", "can_cancel", "can_move", "can_pay", "payment"}
    return [{**{k: v for k, v in _for_patient(a, p).items() if k not in skip}, "requested_at": a.created_at,
             "consent_at": a.consent_at, "consent_withdrawn_at": a.consent_withdrawn_at} for a, p in rows]


# --- The doctor's side ---
@doctor_router.get("/appointments")
def doctor_appointments(
    view: Literal["requests", "upcoming", "previous"] = "requests", page: int = Query(1, ge=1, le=10_000),
    doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db),
):
    mine = db.query(Appointment).filter(Appointment.doctor_id == doctor.id)
    requests = mine.filter(Appointment.status == "requested", Appointment.starts_at > booking.now())
    upcoming = mine.filter(Appointment.status == "confirmed", Appointment.ends_at > booking.now())
    if view == "requests":
        query = requests.order_by(Appointment.starts_at)
    elif view == "upcoming":
        query = upcoming.order_by(Appointment.starts_at)
    else:
        query = mine.filter(or_(
            Appointment.status.in_(("declined", "cancelled", "completed")),
            (Appointment.status == "requested") & (Appointment.starts_at <= booking.now()),
            (Appointment.status == "confirmed") & (Appointment.ends_at <= booking.now()),
        )).order_by(Appointment.starts_at.desc(), Appointment.id.desc())
    total = query.count()
    rows = query.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    paid = payments.of_visits(db, rows)
    return {
        "booking_open": booking_open(db),
        "items": [_for_doctor(a, paid.get(a.id)) for a in rows],
        "total": total, "page": page, "total_pages": _pages(total),
        "counts": {"requests": requests.count(), "upcoming": upcoming.count()},
    }


def _doctors_visit(db: Session, doctor: User, appointment_id: int, version: int):
    row, patient, user, profile = _locked(db, appointment_id, version, doctor_id=doctor.id)
    if not is_verified(user, profile):  # it may have ended since this request began
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only verified doctors can use this page.")
    return row, patient


def _answer(db: Session, background: BackgroundTasks, doctor: User, row: Appointment, patient: User,
            action: str) -> dict:
    audit.record(db, action, actor=doctor, target_type="appointment", target_id=row.id)
    job = email_job(patient, "appointment_update")
    db.commit()
    send_later(background, job)
    return _for_doctor(row)


@doctor_router.post("/appointments/{appointment_id}/accept")
def accept(
    appointment_id: int, payload: Seen, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    row, patient = _doctors_visit(db, doctor, appointment_id, payload.version)
    if row.status != "requested" or row.starts_at <= booking.now():
        raise _conflict("This request can no longer be answered.")
    row.status, row.version, row.updated_at = "confirmed", row.version + 1, booking.now()
    notify(db, row.patient_id, "appointment_accepted", row.id)
    return _answer(db, background, doctor, row, patient, "appointment.accepted")


@doctor_router.post("/appointments/{appointment_id}/decline")
def decline(
    appointment_id: int, payload: Closing, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    row, patient = _doctors_visit(db, doctor, appointment_id, payload.version)
    if row.status != "requested" or row.starts_at <= booking.now():
        raise _conflict("This request can no longer be answered.")
    close(row, "declined", "doctor", payload.reason)
    notify(db, row.patient_id, "appointment_declined", row.id)
    return _answer(db, background, doctor, row, patient, "appointment.declined")


@doctor_router.post("/appointments/{appointment_id}/cancel")
def cancel_as_doctor(
    appointment_id: int, payload: Closing, background: BackgroundTasks,
    doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    row, patient = _doctors_visit(db, doctor, appointment_id, payload.version)
    if row.status != "confirmed" or row.starts_at <= booking.now():
        raise _conflict("Only a confirmed appointment that has not started can be cancelled.")
    close(row, "cancelled", "doctor", payload.reason)
    notify(db, row.patient_id, "appointment_cancelled", row.id)
    return _answer(db, background, doctor, row, patient, "appointment.cancelled")


@doctor_router.post("/appointments/{appointment_id}/complete")
def complete(
    appointment_id: int, payload: Seen, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    row, _ = _doctors_visit(db, doctor, appointment_id, payload.version)
    if row.status != "confirmed" or row.starts_at > booking.now():
        raise _conflict("Only a confirmed appointment that has started can be completed.")
    row.status, row.version, row.updated_at = "completed", row.version + 1, booking.now()
    audit.record(db, "appointment.completed", actor=doctor, target_type="appointment", target_id=row.id)
    db.commit()
    return _for_doctor(row)


@doctor_router.put("/booking")
def switch_public_profile(
    payload: PublicProfile, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db),
):
    """Nobody is shown to patients until they say so themselves."""
    profile = locked_profile(db, doctor.id)
    if payload.accepting:
        if not payload.consent:
            raise _conflict("Please agree to show your profile to patients first.")
        if profile.bookings_blocked_at:
            raise _conflict("An admin has stopped bookings for your account. Please contact support.")
        if not db.query(Availability.id).filter(Availability.doctor_id == doctor.id).first():
            raise _conflict("Please save your weekly hours first.")
        profile.accepting_bookings, profile.public_consent_at = True, utc_now()
    else:
        booking.stop_public(profile)
    audit.record(db, "doctor.profile_shown" if payload.accepting else "doctor.profile_hidden", actor=doctor,
                 target_type="user", target_id=doctor.id)
    db.commit()
    return {"accepting_bookings": profile.accepting_bookings}


# --- Oversight. No patient name, note, phone number or specialty of the visit is returned. ---
def _for_admin(a: Appointment, profile: DoctorProfile | None) -> dict:
    profile = _checked(profile)
    return {
        "id": a.id, "version": a.version, "doctor_id": a.doctor_id,
        "doctor_name": profile.full_name if profile else a.doctor_name,
        "starts_at": a.starts_at, "status": _shown_status(a), "closed_by": a.closed_by, "created_at": a.created_at,
        "can_cancel": a.status in ACTIVE and a.starts_at > booking.now(),
        "bookings_blocked": bool(profile and profile.bookings_blocked_at),
    }


@admin_router.get("")
def admin_list(
    state: Literal["", "requested", "confirmed", "declined", "cancelled", "completed", "expired"] = "",
    doctor_id: int | None = Query(None, ge=1), page: int = Query(1, ge=1, le=10_000), db: Session = Depends(get_db),
):
    query = db.query(Appointment, DoctorProfile).outerjoin(
        DoctorProfile, DoctorProfile.user_id == Appointment.doctor_id)
    if state == "expired":
        query = query.filter(Appointment.status == "requested", Appointment.starts_at <= booking.now())
    elif state:
        query = query.filter(Appointment.status == state)
        if state == "requested":
            query = query.filter(Appointment.starts_at > booking.now())
    if doctor_id:
        query = query.filter(Appointment.doctor_id == doctor_id)
    total = query.count()
    rows = query.order_by(Appointment.id.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    counts = dict(db.query(Appointment.status, func.count()).group_by(Appointment.status).all())
    return {
        "booking_open": booking_open(db), "doctors_visible": visible_doctors(db).count(), "counts": counts,
        "items": [_for_admin(a, p) for a, p in rows], "total": total, "page": page, "total_pages": _pages(total),
    }


@admin_router.put("/booking")
def switch_booking(
    payload: Switch, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    db.merge(SiteSetting(key=booking.BOOKING_SETTING, value=payload.open, updated_at=utc_now()))
    audit.record(db, "booking.opened" if payload.open else "booking.closed", actor=admin, request=request,
                 target_type="booking", target_id=None)
    db.commit()
    return {"booking_open": payload.open}


@admin_router.post("/{appointment_id}/cancel")
def cancel_as_admin(
    appointment_id: int, payload: Closing, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    row, patient, doctor, profile = _locked(db, appointment_id, payload.version)
    if row.status not in ACTIVE or row.starts_at <= booking.now():
        raise _conflict("This appointment can no longer be cancelled.")
    if admin.id in (row.patient_id, row.doctor_id):
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    close(row, "cancelled", "admin", payload.reason)
    audit.record(db, "appointment.cancelled", actor=admin, request=request, target_type="appointment", target_id=row.id)
    jobs = []
    for person in filter(None, (patient, doctor)):
        notify(db, person.id, "appointment_cancelled", row.id)
        jobs.append(email_job(person, "appointment_update"))
    db.commit()
    send_later(background, *jobs)
    return _for_admin(row, profile)


@admin_router.post("/{appointment_id}/patient-account")
def find_patient_account(
    appointment_id: int, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    """For a report of abuse: the account number only. Each use is recorded."""
    enforce([(f"admin-view:{admin.id}", 100, HOUR)])
    row = db.get(Appointment, appointment_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    audit.record(db, "appointment.patient_looked_up", actor=admin, request=request, target_type="appointment",
                 target_id=row.id)
    db.commit()
    return {"account_id": row.patient_id}


def _any_doctor(db: Session, user_id: int, admin: User) -> DoctorProfile:
    if user_id == admin.id:
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    _, _, profile = lock_people(db, user_id, user_id)
    if profile is None or profile.status != "approved":
        raise _conflict("This account is not a verified doctor.")
    return profile


@admin_router.post("/doctors/{user_id}/block")
def block_bookings(
    user_id: int, payload: Reason, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    """Hides the doctor from booking. Visits already made stay as they are."""
    profile = _any_doctor(db, user_id, admin)
    if profile.bookings_blocked_at is None:
        booking.stop_public(profile)
        profile.bookings_blocked_at, profile.bookings_blocked_reason = utc_now(), payload.reason
        audit.record(db, "doctor.bookings_blocked", actor=admin, request=request, target_type="user", target_id=user_id)
        notify(db, user_id, "doctor_bookings_blocked")
        db.commit()
    return {"bookings_blocked": True}


@admin_router.post("/doctors/{user_id}/unblock")
def unblock_bookings(
    user_id: int, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    profile = _any_doctor(db, user_id, admin)
    if profile.bookings_blocked_at is not None:
        profile.bookings_blocked_at = profile.bookings_blocked_reason = None
        audit.record(db, "doctor.bookings_unblocked", actor=admin, request=request, target_type="user", target_id=user_id)
        notify(db, user_id, "doctor_bookings_unblocked")
        db.commit()
    return {"bookings_blocked": False}
