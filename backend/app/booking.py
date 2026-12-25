"""Rules of appointments that several parts of the app share.

Lock order, always the same so that two requests can never wait for each other:
patient's own lock, account rows by number, the doctor's profile, then appointments.
"""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from app import audit
from app.config import settings
from app.mailer import send_link_email
from app.models import Appointment, Availability, DoctorProfile, Notification, SiteSetting, TimeOff, User
from app.security import utc_now

DHAKA = timezone(timedelta(hours=6))  # Bangladesh has no daylight saving time
ACTIVE = ("requested", "confirmed")
BOOKING_SETTING = "booking_open"
NOTICE = timedelta(hours=2)  # the latest time to book, move, or cancel a confirmed visit
WINDOW_DAYS = 30
MAX_ACTIVE = 5
MAX_MOVES = 3
KEEP_SHARED = timedelta(days=90)
ACCOUNT_GONE = "This account is no longer available."


def now() -> datetime:
    return datetime.now(timezone.utc)


def booking_open(db: Session) -> bool:
    """Closed until an admin opens it."""
    setting = db.get(SiteSetting, BOOKING_SETTING, populate_existing=True)
    return setting is not None and setting.value is True


# --- People ---
def lock_people(db: Session, patient_id: int, doctor_id: int | None):
    """Both accounts and the doctor's profile, read fresh and held until the end of the request.

    An admin who suspends an account, or ends a verification, waits for this or goes first.
    """
    ids = {patient_id, doctor_id} - {None}
    people = {
        u.id: u for u in db.query(User).filter(User.id.in_(ids)).order_by(User.id)
        .populate_existing().with_for_update(read=True)
    }
    profile = (
        db.query(DoctorProfile).filter(DoctorProfile.user_id == doctor_id)
        .populate_existing().with_for_update().first()
    )
    return people.get(patient_id), people.get(doctor_id), profile


def is_verified(user: User | None, profile: DoctorProfile | None) -> bool:
    return bool(
        user and profile and user.role == "doctor" and user.suspended_at is None and profile.status == "approved"
    )


def takes_bookings(user: User | None, profile: DoctorProfile | None) -> bool:
    return is_verified(user, profile) and profile.accepting_bookings and profile.bookings_blocked_at is None


def visible_doctors(db: Session):
    """The same rules as takes_bookings, for lists."""
    return db.query(DoctorProfile).join(User, User.id == DoctorProfile.user_id).filter(
        User.role == "doctor", User.suspended_at.is_(None), DoctorProfile.status == "approved",
        DoctorProfile.accepting_bookings.is_(True), DoctorProfile.bookings_blocked_at.is_(None),
    )


# --- Time ---
def _at(day: date, minutes: int) -> datetime:
    return datetime.combine(day, time(0), DHAKA) + timedelta(minutes=minutes)


def _day_slots(hours: list[Availability], day: date) -> list[tuple[datetime, datetime]]:
    found = []
    for row in hours:
        if row.weekday != day.isoweekday() % 7:  # 0 is Sunday
            continue
        start = row.start_time.hour * 60 + row.start_time.minute
        end = row.end_time.hour * 60 + row.end_time.minute
        while start + row.slot_minutes <= end:
            found.append((_at(day, start), _at(day, start + row.slot_minutes)))
            start += row.slot_minutes
    return sorted(found)


def free_slots(db: Session, doctor_id: int, only: date | None = None, moving: int | None = None):
    """Free (start, end) pairs, in Bangladesh time. Taken times are simply absent."""
    earliest = now() + NOTICE
    today = now().astimezone(DHAKA).date()
    days = [today + timedelta(days=n) for n in range(WINDOW_DAYS + 1)]
    if only is not None:
        days = [d for d in days if d == only]
    if not days:
        return []
    hours = db.query(Availability).filter(Availability.doctor_id == doctor_id).all()
    off = [(o.start_date, o.end_date) for o in db.query(TimeOff).filter(
        TimeOff.doctor_id == doctor_id, TimeOff.end_date >= days[0], TimeOff.start_date <= days[-1])]
    busy = [(a.starts_at, a.ends_at) for a in db.query(Appointment.starts_at, Appointment.ends_at).filter(
        Appointment.doctor_id == doctor_id, Appointment.status.in_(ACTIVE), Appointment.id != (moving or 0),
        Appointment.ends_at > _at(days[0], 0), Appointment.starts_at < _at(days[-1], 24 * 60))]
    return [
        (start, end)
        for day in days if not any(a <= day <= b for a, b in off)
        for start, end in _day_slots(hours, day)
        if start >= earliest and not any(start < b and a < end for a, b in busy)
    ]


# --- News ---
def notify(db: Session, user_id: int, kind: str, appointment_id: int | None = None) -> None:
    """Adds the notification. The caller commits."""
    db.add(Notification(user_id=user_id, kind=kind, appointment_id=appointment_id))


def email_job(user: User | None, purpose: str) -> tuple[str, str, str] | None:
    """The email only says that there is news: no name, time, reason or health detail."""
    if user is None or not settings.email_enabled or not user.email_verified or user.suspended_at:
        return None
    page = "doctor/appointments" if purpose == "appointment_request" else "dashboard/appointments"
    if purpose.startswith("blood"):
        page = "dashboard/blood-bank"
    if purpose == "account_news":
        page = "login"
    if purpose == "appointment_update" and user.role == "doctor":
        page = "login"
    return user.email, purpose, f"{settings.FRONTEND_ORIGIN}/{page}"


def send_later(background, *jobs) -> None:
    for job in dict.fromkeys(j for j in jobs if j):
        background.add_task(send_link_email, *job)


# --- What happens to visits when an account or place changes ---
def close(appointment: Appointment, status: str, by: str, reason: str | None = None) -> None:
    appointment.status, appointment.closed_by, appointment.reason = status, by, reason
    appointment.version += 1
    appointment.updated_at = now()


def _future(db: Session, *conditions) -> list[Appointment]:
    return (
        db.query(Appointment).filter(Appointment.status.in_(ACTIVE), Appointment.starts_at > now(), *conditions)
        .order_by(Appointment.id).populate_existing().with_for_update().all()
    )


def cancel_future(db: Session, user_id: int, by: str, *, as_doctor_only: bool = False) -> list:
    """Cancels coming visits of an account that is leaving, and tells the other side. The caller commits."""
    mine = Appointment.doctor_id == user_id
    rows = _future(db, mine if as_doctor_only else or_(mine, Appointment.patient_id == user_id))
    jobs = []
    for row in rows:
        close(row, "cancelled", by, ACCOUNT_GONE)
        other = row.patient_id if row.doctor_id == user_id else row.doctor_id
        notify(db, other, "appointment_cancelled", row.id)
        audit.record(db, "appointment.cancelled", actor_role="system", target_type="appointment", target_id=row.id)
        jobs.append(email_job(db.get(User, other), "appointment_update"))
    return jobs


def place_changed(db: Session, doctor_id: int) -> list:
    rows = _future(db, Appointment.doctor_id == doctor_id)
    for row in rows:
        notify(db, row.patient_id, "appointment_place_changed", row.id)
    return [email_job(db.get(User, row.patient_id), "appointment_update") for row in rows]


def forget_shared(db: Session) -> int:
    """Notes and phone numbers are erased 90 days after the visit time."""
    count = db.query(Appointment).filter(
        Appointment.ends_at < now() - KEEP_SHARED,
        or_(Appointment.note.isnot(None), Appointment.contact_phone.isnot(None)),
    ).update({Appointment.note: None, Appointment.contact_phone: None}, synchronize_session=False)
    if count:
        audit.record(db, "appointment.details_expired", target_type="appointments", target_id=None, count=count)
    db.commit()
    return count


REMIND_AHEAD = timedelta(hours=26)
REMIND_LATEST = timedelta(hours=3)


def remind(db: Session) -> list:
    """Tells both people about a confirmed visit, about a day ahead. Once for each time that was agreed."""
    rows = db.query(Appointment).filter(
        Appointment.status == "confirmed", Appointment.reminded_at.is_(None),
        Appointment.starts_at > now() + REMIND_LATEST, Appointment.starts_at <= now() + REMIND_AHEAD,
        # Someone who agreed a moment ago does not need a reminder yet.
        Appointment.updated_at < now() - timedelta(hours=1),
    ).order_by(Appointment.id).limit(200).with_for_update(skip_locked=True).all()
    jobs = []
    for row in rows:
        row.reminded_at = now()
        for person in (row.patient_id, row.doctor_id):
            if person:
                notify(db, person, "appointment_reminder", row.id)
                jobs.append(email_job(db.get(User, person), "appointment_update"))
    db.commit()
    return jobs


def one_booking_at_a_time(db: Session, patient_id: int) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(7204, :id)"), {"id": patient_id})


def stop_public(profile: DoctorProfile) -> None:
    profile.accepting_bookings, profile.public_consent_at = False, None
    profile.updated_at = utc_now()
