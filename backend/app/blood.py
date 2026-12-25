"""Real blood donors: who may be listed, who may be asked, and when contact details are shared.

A phone number is given to one person only, after the donor accepts that person's request, and only
while the request is open. Medinexa checks no blood group and no health: the hospital does.

Lock order: the requester's own lock, account rows by number, the lock of one blood group in one
district, the donor profile, requests by number, then contacts.
"""

import re
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app import audit, data_service
from app.admin import PAGE_SIZE, Reason, _pages, changing_admin, get_admin
from app.booking import DHAKA, email_job, notify, now, send_later
from app.database import ReleasingRoute, get_db
from app.doctor import ContactDetails, _required, changing_user
from app.models import DonorContact, DonorProfile, DonorRequest, Notification, SiteSetting, User, UserReport
from app.rate_limit import DAY, HOUR, MINUTE, enforce, too_many
from app.schemas import VALID_BLOOD_GROUPS, MessageResponse
from app.security import get_current_user, utc_now

SETTING = data_service.BLOOD_SETTING
# Usual limits in Bangladesh. They only filter the list: the hospital decides about each person.
MIN_AGE, MAX_AGE = 18, 60
REST = timedelta(days=120)
FRESH = timedelta(days=180)  # after this a donor must say again that they are available
FORGET_DONOR = timedelta(days=365)
AHEAD = 30
AUTO_ASK = 10
MAX_ASKED = 30
MAX_PER_WEEK = 3  # questions to one donor
MAX_OPEN = 2
FORGET_CONTACT = timedelta(days=30)
FORGET_ASKS = timedelta(days=90)
FORGET_REPORTS = timedelta(days=365)

CLOSED = "The blood donor service is not open right now."
CONFIRM_EMAIL = "Please confirm your email address first."

router = APIRouter(prefix="/api", route_class=ReleasingRoute)
admin_router = APIRouter(prefix="/api/admin/blood", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _missing(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def today() -> date:
    return now().astimezone(DHAKA).date()


def _years_ago(years: int) -> date:
    day = today()
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def is_open(db: Session) -> bool:
    setting = db.get(SiteSetting, SETTING, populate_existing=True)
    return setting is not None and setting.value is True


def _must_be_open(db: Session, user: User) -> None:
    if not is_open(db):
        raise _conflict(CLOSED)
    if not user.email_verified:
        raise _conflict(CONFIRM_EMAIL)


# --- Input ---
def _group(value: str) -> str:
    value = value.strip().upper()
    if value not in VALID_BLOOD_GROUPS:
        raise ValueError("Blood group must be one of A+, A-, B+, B-, AB+, AB-, O+, O-.")
    return value


def _no_number(value: str) -> str:
    # Any script: Bangla digits count too.
    if re.search(r"(?:\d[\s().-]*){7}", value):
        raise ValueError("Please do not write a phone number here.")
    return value


_HOME = re.compile(r"\b(?:house|flat|apartment|apt|holding|floor)\b|বাসা|বাড়ি|ফ্ল্যাট|হোল্ডিং|তলা", re.IGNORECASE)


class Place(BaseModel):
    division: str = Field(..., max_length=100)
    district: str = Field(..., max_length=100)
    area: str | None = Field(default=None, max_length=60)

    @field_validator("area")
    @classmethod
    def only_an_area(cls, v: str | None) -> str | None:
        if not v or not v.strip():
            return None
        v = _no_number(_required(v, 2))
        if _HOME.search(v):
            raise ValueError("Please write only the area, not a house or flat address.")
        return v

    @model_validator(mode="after")
    def known_place(self):
        if self.district not in data_service.blood_places().get(self.division, []):
            raise ValueError("Please choose a division and district from the list.")
        return self


class DonorDetails(Place):
    full_name: str = Field(..., max_length=150)
    shown_name: str = Field(..., max_length=40)
    blood_group: str
    phone: str = Field(..., max_length=30)
    date_of_birth: date
    last_donation: date | None = None
    truthful: Literal[True]
    consent: Literal[True]

    @field_validator("full_name")
    @classmethod
    def has_name(cls, v: str) -> str:
        return _required(v, 3)

    @field_validator("shown_name")
    @classmethod
    def safe_name(cls, v: str) -> str:
        return _no_number(_required(v, 2))

    _check_group = field_validator("blood_group")(classmethod(lambda cls, v: _group(v)))
    _check_phone = field_validator("phone")(classmethod(lambda cls, v: ContactDetails.bangladesh_mobile(v)))

    @field_validator("date_of_birth")
    @classmethod
    def right_age(cls, v: date) -> date:
        if not _years_ago(MAX_AGE + 1) < v <= _years_ago(MIN_AGE):
            raise ValueError("Donors must be between 18 and 60 years old.")
        return v

    @field_validator("last_donation")
    @classmethod
    def in_the_past(cls, v: date | None) -> date | None:
        if v is not None and not today() - timedelta(days=365 * 45) < v <= today():
            raise ValueError("Please enter a correct date for your last donation.")
        return v


class Pause(BaseModel):
    paused: bool


class NewRequest(Place):
    blood_group: str
    units: int = Field(..., ge=1, le=10)
    hospital: str = Field(..., max_length=200)
    needed_on: date
    relation: Literal["self", "family", "other"]
    contact_name: str = Field(..., max_length=150)
    contact_phone: str = Field(..., max_length=30)
    note: str | None = Field(default=None, max_length=300)
    authorized: Literal[True]
    consent: Literal[True]

    _check_group = field_validator("blood_group")(classmethod(lambda cls, v: _group(v)))
    _check_phone = field_validator("contact_phone")(classmethod(lambda cls, v: ContactDetails.bangladesh_mobile(v)))

    @field_validator("hospital", "contact_name")
    @classmethod
    def has_text(cls, v: str) -> str:
        return _required(v, 3)

    @field_validator("hospital", "note")
    @classmethod
    def without_number(cls, v: str | None) -> str | None:
        return _no_number(_required(v, 1)) if v and v.strip() else None

    @field_validator("needed_on")
    @classmethod
    def soon(cls, v: date) -> date:
        if not today() <= v <= today() + timedelta(days=AHEAD):
            raise ValueError("Choose a date from today to 30 days ahead.")
        return v


class Ask(BaseModel):
    donor_id: int


class Share(BaseModel):
    share: Literal[True]


class Refuse(BaseModel):
    never_again: bool = False


class Close(BaseModel):
    result: Literal["fulfilled", "cancelled"]


class NewReport(BaseModel):
    contact_id: int
    kind: Literal["money", "fake", "rude", "wrong_number", "other"]
    details: str = Field(..., max_length=500)

    @field_validator("details")
    @classmethod
    def has_details(cls, v: str) -> str:
        return _required(v, 5)


class Handled(BaseModel):
    result: Literal["acted", "dismissed"]


class Switch(BaseModel):
    open: bool


# --- Who is listed ---
def listed(db: Session):
    """Donors who agreed, are available, and are inside the usual age limits today."""
    return db.query(DonorProfile).join(User, User.id == DonorProfile.user_id).filter(
        User.suspended_at.is_(None), User.email_verified_at.isnot(None),
        DonorProfile.paused.is_(False), User.donor_blocked_at.is_(None),
        DonorProfile.confirmed_at > now() - FRESH,
        DonorProfile.date_of_birth <= _years_ago(MIN_AGE), DonorProfile.date_of_birth > _years_ago(MAX_AGE + 1),
    )


def _rested():
    return or_(DonorProfile.last_donation.is_(None), DonorProfile.last_donation <= today() - REST)


def _askable(db: Session, requester_id: int):
    """Listed donors whom this person may ask: rested, not asked too often, and not blocked between the two."""
    past, asked_for = aliased(DonorContact), aliased(DonorRequest)
    recent = (
        db.query(func.count(DonorContact.id)).filter(
            DonorContact.donor_id == DonorProfile.user_id, DonorContact.asked_at > now() - timedelta(days=7))
        .correlate(DonorProfile).scalar_subquery()
    )
    never = db.query(past.id).join(asked_for, asked_for.id == past.request_id).filter(
        past.never_again.is_(True), past.donor_id == DonorProfile.user_id, asked_for.requester_id == requester_id)
    # The same pair the other way round, if the two once met in opposite roles.
    other = db.query(past.id).join(asked_for, asked_for.id == past.request_id).filter(
        past.never_again.is_(True), past.donor_id == requester_id, asked_for.requester_id == DonorProfile.user_id)
    return listed(db).filter(
        _rested(), DonorProfile.user_id != requester_id, recent < MAX_PER_WEEK,
        ~never.correlate(DonorProfile).exists(), ~other.correlate(DonorProfile).exists(),
    )


def _one_at_a_time(db: Session, blood_group: str, district: str) -> None:
    """Requests that arrive together must see each other's questions, or a donor is asked too often."""
    db.execute(text("SELECT pg_advisory_xact_lock(7206, hashtext(:key))"), {"key": f"{blood_group} {district}"})


def _lock_users(db: Session, *ids: int) -> dict[int, User]:
    return {u.id: u for u in db.query(User).filter(User.id.in_(ids)).order_by(User.id)
            .populate_existing().with_for_update(read=True)}


def _shares(contact: DonorContact, request: DonorRequest) -> bool:
    return contact.status == "accepted" and request.status == "open" and not _over(request)


def _over(request: DonorRequest) -> bool:
    return request.needed_on + timedelta(days=1) < today()


def _shown_status(request: DonorRequest) -> str:
    return "expired" if request.status == "open" and _over(request) else request.status


# --- The donor's own page ---
def _own_profile(p: DonorProfile, blocked: User | None = None) -> dict:
    ready = p.last_donation + REST if p.last_donation else None
    return {
        "full_name": p.full_name, "shown_name": p.shown_name, "blood_group": p.blood_group, "phone": p.phone,
        "division": p.division, "district": p.district, "area": p.area, "date_of_birth": p.date_of_birth,
        "last_donation": p.last_donation, "paused": p.paused,
        "blocked_reason": blocked.donor_blocked_reason if blocked else None,
        "needs_confirming": p.confirmed_at <= now() - FRESH,
        "resting_until": ready if ready and ready > today() else None,
        "age_ok": _years_ago(MAX_AGE + 1) < p.date_of_birth <= _years_ago(MIN_AGE),
    }


def _for_donor(contact: DonorContact, request: DonorRequest) -> dict:
    live = _shown_status(request) == "open" and contact.status in ("asked", "accepted")
    shared = _shares(contact, request)
    return {
        "id": contact.id, "status": contact.status, "asked_at": contact.asked_at,
        "request_status": _shown_status(request), "blood_group": request.blood_group, "units": request.units,
        "hospital": request.hospital, "division": request.division, "district": request.district,
        "area": request.area, "needed_on": request.needed_on, "relation": request.relation,
        "note": request.note if live else None,
        "contact_name": request.contact_name if shared else None,
        "contact_phone": request.contact_phone if shared else None,
    }


@router.get("/blood/places")
def places(_: User = Depends(get_current_user)):
    return data_service.blood_places()


@router.get("/donor")
def my_donor_page(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(DonorProfile).filter(DonorProfile.user_id == user.id).first()
    rows = (
        db.query(DonorContact, DonorRequest).join(DonorRequest, DonorRequest.id == DonorContact.request_id)
        .filter(DonorContact.donor_id == user.id).order_by(DonorContact.id.desc()).limit(50)
    )
    return {
        "open": is_open(db), "email_verified": user.email_verified,
        "profile": _own_profile(profile, user) if profile else None,
        "asks": [_for_donor(c, r) for c, r in rows],
        "has_requests": db.query(DonorRequest.id).filter(DonorRequest.requester_id == user.id).first() is not None,
    }


@router.put("/donor")
def save_donor(payload: DonorDetails, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    _must_be_open(db, user)
    enforce([(f"donor-save:{user.id}", 10, DAY)])
    profile = db.query(DonorProfile).filter(DonorProfile.user_id == user.id).with_for_update().first()
    new = profile is None
    if new:
        profile = DonorProfile(user_id=user.id, paused=False)
        db.add(profile)
    for field, value in payload.model_dump(exclude={"truthful", "consent"}).items():
        setattr(profile, field, value)
    profile.consent_at = profile.confirmed_at = profile.updated_at = now()
    if new:
        audit.record(db, "donor.registered", actor=user, target_type="user", target_id=user.id)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "phone" in str(exc.orig):
            raise _conflict("This phone number is already used by another donor. If it is yours, please contact support.") from exc
        raise _conflict("Please try again.") from exc
    return my_donor_page(user, db)


def _own(db: Session, user: User) -> DonorProfile:
    profile = db.query(DonorProfile).filter(DonorProfile.user_id == user.id).with_for_update().first()
    if profile is None:
        raise _missing("You are not registered as a donor.")
    return profile


@router.post("/donor/pause")
def pause_donor(payload: Pause, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    profile = _own(db, user)
    profile.paused, profile.updated_at = payload.paused, now()
    if not payload.paused:
        profile.confirmed_at = now()
    audit.record(db, "donor.paused" if payload.paused else "donor.resumed", actor=user, target_type="user",
                 target_id=user.id)
    db.commit()
    return my_donor_page(user, db)


@router.delete("/donor", response_model=MessageResponse)
def withdraw_donor(
    background: BackgroundTasks, user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """Removes the donor's details for good. Contact sharing ends at once. Works even while the service is closed."""
    profile = _own(db, user)
    jobs = _leave_as_donor(db, user.id)
    db.delete(profile)
    audit.record(db, "donor.withdrawn", actor=user, target_type="user", target_id=user.id)
    db.commit()
    send_later(background, *jobs)
    return MessageResponse(message="You are no longer on the donor list. Your donor details have been deleted.")


def _locked_ask(db: Session, user: User, contact_id: int):
    found = (
        db.query(DonorContact.request_id, DonorRequest.requester_id)
        .join(DonorRequest, DonorRequest.id == DonorContact.request_id)
        .filter(DonorContact.id == contact_id, DonorContact.donor_id == user.id).first()
    )
    if found is None:
        raise _missing("Request not found.")
    people = _lock_users(db, user.id, found.requester_id)
    request = db.query(DonorRequest).filter(DonorRequest.id == found.request_id).populate_existing().with_for_update().one()
    contact = db.query(DonorContact).filter(DonorContact.id == contact_id).populate_existing().with_for_update().one()
    return contact, request, people.get(found.requester_id)


GONE = "This request is no longer open."


@router.post("/donor/asks/{contact_id}/accept")
def accept_ask(
    contact_id: int, payload: Share, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """The donor agrees to share their name and phone number with this one person."""
    contact, request, requester = _locked_ask(db, user, contact_id)
    if contact.status != "asked" or request.status != "open" or _over(request) or not is_open(db):
        raise _conflict(GONE)
    profile = db.query(DonorProfile).filter(DonorProfile.user_id == user.id).first()
    if profile is None or user.donor_blocked_at or not _own_profile(profile)["age_ok"]:
        raise _conflict("Your donor profile is not active.")
    contact.status, contact.answered_at = "accepted", now()
    audit.record(db, "donor.accepted", actor=user, target_type="donor_request", target_id=request.id)
    notify(db, request.requester_id, "blood_donor_accepted")
    job = email_job(requester, "blood_update")
    db.commit()
    send_later(background, job)
    return _for_donor(contact, request)


@router.post("/donor/asks/{contact_id}/decline")
def decline_ask(
    contact_id: int, payload: Refuse, user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    contact, request, _ = _locked_ask(db, user, contact_id)
    if contact.status != "asked":
        raise _conflict(GONE)
    contact.status, contact.answered_at, contact.never_again = "declined", now(), payload.never_again
    db.commit()
    return _for_donor(contact, request)


@router.post("/donor/asks/{contact_id}/stop")
def stop_sharing(
    contact_id: int, background: BackgroundTasks, user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    contact, request, requester = _locked_ask(db, user, contact_id)
    if contact.status != "accepted":
        raise _conflict("You are not sharing your details for this request.")
    was_shared = _shares(contact, request)
    contact.status = "stopped"
    audit.record(db, "donor.sharing_stopped", actor=user, target_type="donor_request", target_id=request.id)
    job = None
    if was_shared:
        notify(db, request.requester_id, "blood_donor_stopped")
        job = email_job(requester, "blood_update")
    db.commit()
    send_later(background, job)
    return _for_donor(contact, request)


@router.post("/donor/asks/{contact_id}/donated")
def i_donated(contact_id: int, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """The donor's own word. It starts the rest period and ends contact sharing."""
    profile = _own(db, user)
    contact, request, _ = _locked_ask(db, user, contact_id)
    if contact.status != "accepted" or request.status not in ("open", "fulfilled", "expired"):
        raise _conflict("You can only do this for a request that you accepted.")
    contact.status, profile.last_donation, profile.updated_at = "donated", today(), now()
    if request.status == "open":
        notify(db, request.requester_id, "blood_donated")
    db.commit()
    return _for_donor(contact, request)


# --- Searching ---
@router.get("/blood/donors")
def find_donors(
    blood_group: str = Query(..., max_length=3), division: str = Query(..., max_length=100),
    district: str = Query("", max_length=100), area: str = Query("", max_length=60),
    available: Literal["now", "all"] = "now", page: int = Query(1, ge=1, le=100),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Needs a blood group and a place, and shows 20 at a time, so nobody can copy the whole list."""
    enforce([(f"donor-search:{user.id}", 20, MINUTE), (f"donor-search-day:{user.id}", 150, DAY)])
    _must_be_open(db, user)
    query = listed(db).filter(
        DonorProfile.blood_group == blood_group.strip().upper(), DonorProfile.division == division,
        DonorProfile.user_id != user.id)
    if district:
        query = query.filter(DonorProfile.district == district)
    if available == "now":
        query = query.filter(_rested())
    near = func.strpos(func.lower(func.coalesce(DonorProfile.area, "")), area.strip().lower()) > 0
    order = [near.desc()] if area.strip() else []
    total = query.count()
    rows = query.order_by(*order, DonorProfile.district, DonorProfile.id).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    wanted = area.strip().lower()
    return {
        "items": [
            {"id": p.id, "shown_name": p.shown_name, "blood_group": p.blood_group, "division": p.division,
             "district": p.district, "area": p.area, "near": bool(wanted and wanted in (p.area or "").lower()),
             "resting": bool(p.last_donation and p.last_donation > today() - REST)}
            for p in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
    }


# --- Requests ---
def _for_requester(db: Session, request: DonorRequest) -> dict:
    rows = (
        db.query(DonorContact, DonorProfile, User).join(User, User.id == DonorContact.donor_id)
        .outerjoin(DonorProfile, DonorProfile.user_id == DonorContact.donor_id)
        .filter(DonorContact.request_id == request.id).order_by(DonorContact.id).all()
    )
    donors = []
    for contact, profile, person in rows:
        shared = (_shares(contact, request) and profile is not None
                  and person.suspended_at is None and person.donor_blocked_at is None)
        donors.append({
            "contact_id": contact.id, "status": contact.status, "shown_name": profile.shown_name if profile else None,
            "area": profile.area if profile else None,
            "full_name": profile.full_name if shared else None, "phone": profile.phone if shared else None,
        })
    return {
        "id": request.id, "status": _shown_status(request), "blood_group": request.blood_group,
        "units": request.units, "hospital": request.hospital, "division": request.division,
        "district": request.district, "area": request.area, "needed_on": request.needed_on,
        "relation": request.relation, "note": request.note, "contact_name": request.contact_name,
        "contact_phone": request.contact_phone, "reason": request.reason, "created_at": request.created_at,
        "donors": donors,
    }


def _expire(db: Session) -> list[int]:
    """Ends requests whose day has passed. Returns the accounts to tell. The caller commits."""
    rows = db.query(DonorRequest).filter(
        DonorRequest.status == "open", DonorRequest.needed_on < today() - timedelta(days=1),
    ).order_by(DonorRequest.id).with_for_update(skip_locked=True).all()
    for row in rows:
        row.status, row.closed_at = "expired", now()
        _close_asks(db, row.id)
        notify(db, row.requester_id, "blood_request_expired")
    db.flush()
    return [r.requester_id for r in rows]


def _close_asks(db: Session, request_id: int) -> None:
    db.query(DonorContact).filter(DonorContact.request_id == request_id, DonorContact.status == "asked").update(
        {DonorContact.status: "closed"}, synchronize_session=False)


def _add_asks(db: Session, request: DonorRequest, donors: list[DonorProfile]) -> list:
    jobs = []
    for donor in donors:
        db.add(DonorContact(request_id=request.id, donor_id=donor.user_id, status="asked", asked_at=now()))
        notify(db, donor.user_id, "blood_asked")
        jobs.append(email_job(db.get(User, donor.user_id), "blood_asked"))
    return jobs


@router.post("/blood/requests", status_code=status.HTTP_201_CREATED)
def create_request(
    payload: NewRequest, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """Asks up to 10 matching donors in the same district. They see no name or phone number yet."""
    enforce([(f"blood-request:{user.id}", 10, HOUR)])
    db.execute(text("SELECT pg_advisory_xact_lock(7205, :id)"), {"id": user.id})
    person = _lock_users(db, user.id)[user.id]
    _must_be_open(db, person)
    if person.suspended_at:
        raise _conflict(GONE)
    _expire(db)
    mine = db.query(DonorRequest).filter(DonorRequest.requester_id == user.id)
    if mine.filter(DonorRequest.created_at > now() - timedelta(days=1)).count() >= 3:
        db.commit()
        raise too_many(DAY // 4, "You can make 3 blood requests a day. Please try again later.")
    active = mine.filter(DonorRequest.status == "open").all()
    if any(r.blood_group == payload.blood_group for r in active):
        raise _conflict("You already have an open request for this blood group.")
    if len(active) >= MAX_OPEN:
        raise _conflict("You already have 2 open requests. Please close one first.")
    request = DonorRequest(
        requester_id=user.id, status="open", consent_at=now(), created_at=now(),
        **payload.model_dump(exclude={"authorized", "consent"}))
    db.add(request)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("There is already an open request for this blood group with this phone number.") from exc
    _one_at_a_time(db, request.blood_group, request.district)
    same_area = func.lower(func.coalesce(DonorProfile.area, "")) == (request.area or "-").lower()
    last_asked = (
        db.query(func.max(DonorContact.asked_at)).filter(DonorContact.donor_id == DonorProfile.user_id)
        .correlate(DonorProfile).scalar_subquery()
    )
    donors = _askable(db, user.id).filter(
        DonorProfile.blood_group == request.blood_group, DonorProfile.division == request.division,
        DonorProfile.district == request.district,
    ).order_by(same_area.desc(), last_asked.asc().nullsfirst(), DonorProfile.id).limit(AUTO_ASK).all()
    jobs = _add_asks(db, request, donors)
    audit.record(db, "blood.requested", actor=user, target_type="donor_request", target_id=request.id,
                 count=len(donors))
    db.commit()
    send_later(background, *jobs)
    return _for_requester(db, request)


@router.get("/blood/requests")
def my_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(DonorRequest).filter(DonorRequest.requester_id == user.id).order_by(DonorRequest.id.desc()).limit(30)
    return {"open": is_open(db), "email_verified": user.email_verified, "items": [_for_requester(db, r) for r in rows]}


def _own_request(db: Session, request_id: int, **owner) -> DonorRequest:
    row = db.query(DonorRequest).filter_by(id=request_id, **owner).populate_existing().with_for_update().first()
    if row is None:
        raise _missing("Request not found.")
    return row


@router.post("/blood/requests/{request_id}/ask")
def ask_donor(
    request_id: int, payload: Ask, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """Asks one more donor from the search results."""
    enforce([(f"donor-ask:{user.id}", 20, HOUR), (f"donor-ask-day:{user.id}", 40, DAY)])
    _must_be_open(db, user)
    found = db.query(DonorProfile.user_id, DonorProfile.blood_group, DonorProfile.district).filter(
        DonorProfile.id == payload.donor_id).first()
    if found is None:
        raise _missing("This donor cannot be asked right now. Please choose another.")
    donor_user = found.user_id
    people = _lock_users(db, user.id, donor_user)
    _one_at_a_time(db, found.blood_group, found.district)
    request = _own_request(db, request_id, requester_id=user.id)
    if request.status != "open" or _over(request):
        raise _conflict(GONE)
    donor = _askable(db, user.id).filter(
        DonorProfile.id == payload.donor_id, DonorProfile.blood_group == request.blood_group).first()
    # One answer for every reason, so a donor's private choices are not given away.
    if donor is None or donor_user not in people:
        raise _conflict("This donor cannot be asked right now. Please choose another.")
    asked = db.query(DonorContact).filter(DonorContact.request_id == request.id)
    if asked.filter(DonorContact.donor_id == donor_user).count():
        raise _conflict("You already asked this donor.")
    if asked.count() >= MAX_ASKED:
        raise _conflict("You have asked 30 donors for this request. Please contact a hospital blood bank.")
    jobs = _add_asks(db, request, [donor])
    db.commit()
    send_later(background, *jobs)
    return _for_requester(db, request)


def _end(db: Session, request: DonorRequest, state: str, reason: str | None = None) -> list:
    """Ends a request, stops all sharing, and tells the donors who had accepted. The caller commits."""
    accepted = db.query(DonorContact).filter(
        DonorContact.request_id == request.id, DonorContact.status == "accepted").order_by(DonorContact.id).all()
    request.status, request.closed_at, request.reason = state, now(), reason
    _close_asks(db, request.id)
    for contact in accepted:
        notify(db, contact.donor_id, "blood_request_closed")
    return [email_job(db.get(User, c.donor_id), "blood_update") for c in accepted]


@router.post("/blood/requests/{request_id}/close")
def close_request(
    request_id: int, payload: Close, background: BackgroundTasks,
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    request = _own_request(db, request_id, requester_id=user.id)
    if request.status != "open":
        raise _conflict(GONE)
    jobs = _end(db, request, payload.result)
    audit.record(db, "blood.closed_by_requester", actor=user, target_type="donor_request", target_id=request.id)
    db.commit()
    send_later(background, *jobs)
    return _for_requester(db, request)


# --- Complaints ---
@router.post("/blood/reports", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def report_person(payload: NewReport, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """Only the two people of one contact can report each other. They are never matched again."""
    enforce([(f"report:{user.id}", 5, DAY)])
    row = (
        db.query(DonorContact, DonorRequest).join(DonorRequest, DonorRequest.id == DonorContact.request_id)
        .filter(DonorContact.id == payload.contact_id,
                or_(DonorContact.donor_id == user.id, DonorRequest.requester_id == user.id)).first()
    )
    if row is None:
        raise _missing("Request not found.")
    contact, request = row
    about = request.requester_id if contact.donor_id == user.id else contact.donor_id
    contact.never_again = True
    db.add(UserReport(reporter_id=user.id, about_id=about, contact_id=contact.id, request_id=request.id,
                      kind=payload.kind, details=payload.details, status="open"))
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("You already reported this. An admin will look at it.") from exc
    audit.record(db, "report.created", actor=user, target_type="donor_request", target_id=request.id)
    db.commit()
    return MessageResponse(message="Thank you. An admin will look at this. You will not be matched with this person again.")


# --- Accounts that leave, and cleaning up ---
def _leave_as_donor(db: Session, user_id: int) -> list:
    jobs = []
    asked = db.query(DonorContact.request_id).filter(
        DonorContact.donor_id == user_id, DonorContact.status.in_(("asked", "accepted")))
    db.query(DonorRequest.id).filter(DonorRequest.id.in_(asked)).order_by(DonorRequest.id).with_for_update().all()
    rows = (
        db.query(DonorContact, DonorRequest).join(DonorRequest, DonorRequest.id == DonorContact.request_id)
        .filter(DonorContact.donor_id == user_id, DonorContact.status.in_(("asked", "accepted")))
        .order_by(DonorContact.id).with_for_update(of=DonorContact).all()
    )
    for contact, request in rows:
        if _shares(contact, request):
            notify(db, request.requester_id, "blood_donor_stopped")
            jobs.append(email_job(db.get(User, request.requester_id), "blood_update"))
        contact.status = "stopped" if contact.status == "accepted" else "closed"
    return jobs


def leave(db: Session, user_id: int) -> list:
    """For a suspended or deleted account: ends its requests and its sharing. The caller commits."""
    jobs = []
    for request in db.query(DonorRequest).filter(
        DonorRequest.requester_id == user_id, DonorRequest.status == "open"
    ).order_by(DonorRequest.id).populate_existing().with_for_update():
        jobs += _end(db, request, "removed")
    return jobs + _leave_as_donor(db, user_id)


def clean_up(db: Session) -> None:
    """Runs at start and daily. Keeps the promises of the privacy page."""
    _expire(db)
    moment = now()
    erased = db.query(DonorRequest).filter(
        DonorRequest.status != "open", DonorRequest.closed_at < moment - FORGET_CONTACT,
        or_(DonorRequest.contact_phone.isnot(None), DonorRequest.note.isnot(None)),
    ).update({DonorRequest.contact_name: None, DonorRequest.contact_phone: None, DonorRequest.note: None},
             synchronize_session=False)
    old = db.query(DonorRequest.id).filter(DonorRequest.closed_at < moment - FORGET_ASKS)
    db.query(DonorContact).filter(
        DonorContact.request_id.in_(old), DonorContact.never_again.is_(False)).delete(synchronize_session=False)
    db.query(UserReport).filter(
        UserReport.handled_at < moment - FORGET_REPORTS).delete(synchronize_session=False)
    # Donors who dropped off the list are asked to confirm, at most once a month.
    for (user_id,) in db.query(DonorProfile.user_id).filter(
        DonorProfile.confirmed_at <= moment - FRESH, DonorProfile.paused.is_(False)).all():
        if not _told_recently(db, user_id):
            notify(db, user_id, "donor_confirm")
    gone = db.query(DonorProfile).filter(DonorProfile.confirmed_at < moment - FORGET_DONOR).delete(synchronize_session=False)
    if erased or gone:
        audit.record(db, "blood.details_expired", target_type="donor_requests", target_id=None, count=erased + gone)
    db.commit()


def _told_recently(db: Session, user_id: int) -> bool:
    return db.query(Notification.id).filter(
        Notification.user_id == user_id, Notification.kind == "donor_confirm",
        Notification.created_at > utc_now() - timedelta(days=30)).first() is not None


def export_data(db: Session, user_id: int) -> dict:
    """For "Download my data". Nothing about the other person is included."""
    profile = db.query(DonorProfile).filter(DonorProfile.user_id == user_id).first()
    requests = db.query(DonorRequest).filter(DonorRequest.requester_id == user_id).order_by(DonorRequest.id)
    asks = (
        db.query(DonorContact, DonorRequest).join(DonorRequest, DonorRequest.id == DonorContact.request_id)
        .filter(DonorContact.donor_id == user_id).order_by(DonorContact.id)
    )
    reports = db.query(UserReport).filter(UserReport.reporter_id == user_id).order_by(UserReport.id)
    return {
        "donor_profile": {**_own_profile(profile), "consent_at": profile.consent_at} if profile else None,
        "donor_requests": [
            {**{k: v for k, v in _for_requester(db, r).items() if k != "donors"}, "consent_at": r.consent_at}
            for r in requests
        ],
        "donor_answers": [
            {"blood_group": r.blood_group, "hospital": r.hospital, "asked_at": c.asked_at, "answer": c.status,
             "answered_at": c.answered_at} for c, r in asks
        ],
        "reports_sent": [{"kind": r.kind, "details": r.details, "status": r.status, "created_at": r.created_at}
                         for r in reports],
    }


# --- Moderation. No phone number, full name, birth date or contact name is returned here. ---
@admin_router.get("")
def overview(db: Session = Depends(get_db)):
    count = lambda query: query.count()  # noqa: E731
    return {
        "open": is_open(db), "donors": count(db.query(DonorProfile)), "listed": count(listed(db)),
        "requests_open": count(db.query(DonorRequest).filter(DonorRequest.status == "open")),
        "reports_open": count(db.query(UserReport).filter(UserReport.status == "open")),
    }


@admin_router.put("/switch")
def switch(payload: Switch, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    db.merge(SiteSetting(key=SETTING, value=payload.open, updated_at=utc_now()))
    audit.record(db, "blood.opened" if payload.open else "blood.closed", actor=admin, request=request,
                 target_type="blood", target_id=None)
    db.commit()
    data_service.refresh_visibility(db)
    return {"open": payload.open}


@admin_router.get("/donors")
def admin_donors(
    state: Literal["", "listed", "paused", "stopped"] = "", blood_group: str = Query("", max_length=3),
    page: int = Query(1, ge=1, le=10_000), db: Session = Depends(get_db),
):
    # Stopped accounts stay in the list after they withdraw, so an admin can allow them again.
    query = db.query(User, DonorProfile).outerjoin(DonorProfile, DonorProfile.user_id == User.id)
    if state == "stopped":
        query = query.filter(User.donor_blocked_at.isnot(None))
    else:
        query = query.filter(DonorProfile.id.isnot(None))
    if state == "listed":
        query = query.filter(DonorProfile.id.in_(listed(db).with_entities(DonorProfile.id)))
    elif state == "paused":
        query = query.filter(DonorProfile.paused.is_(True))
    if blood_group:
        query = query.filter(DonorProfile.blood_group == blood_group)
    total = query.count()
    rows = query.order_by(User.id.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    shown = {i for (i,) in listed(db).filter(
        DonorProfile.user_id.in_([u.id for u, _ in rows])).with_entities(DonorProfile.user_id)}
    return {
        "items": [
            {"account_id": u.id, "shown_name": p and p.shown_name, "blood_group": p and p.blood_group,
             "district": p and p.district, "listed": u.id in shown, "paused": bool(p and p.paused),
             "stopped_reason": u.donor_blocked_reason, "created_at": p and p.created_at}
            for u, p in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
    }


def _any_donor(db: Session, user_id: int, admin: User) -> User:
    if user_id == admin.id:
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    # key_share: notifications to this account need not wait.
    person = db.query(User).filter(User.id == user_id).populate_existing().with_for_update(key_share=True).first()
    if person is None or not (
        person.donor_blocked_at or db.query(DonorProfile.id).filter(DonorProfile.user_id == user_id).first()
    ):
        raise _missing("This account is not a donor.")
    return person


@admin_router.post("/donors/{user_id}/stop")
def stop_donor(
    user_id: int, payload: Reason, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    person = _any_donor(db, user_id, admin)
    jobs = []
    if person.donor_blocked_at is None:
        person.donor_blocked_at, person.donor_blocked_reason = now(), payload.reason
        jobs = _leave_as_donor(db, user_id)
        notify(db, user_id, "donor_stopped")
        audit.record(db, "donor.stopped_by_admin", actor=admin, request=request, target_type="user", target_id=user_id)
        db.commit()
    send_later(background, *jobs)
    return {"stopped": True}


@admin_router.post("/donors/{user_id}/allow")
def allow_donor(
    user_id: int, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    person = _any_donor(db, user_id, admin)
    if person.donor_blocked_at is not None:
        person.donor_blocked_at = person.donor_blocked_reason = None
        notify(db, user_id, "donor_allowed")
        audit.record(db, "donor.allowed_by_admin", actor=admin, request=request, target_type="user", target_id=user_id)
        db.commit()
    return {"stopped": False}


@admin_router.get("/requests")
def admin_requests(
    state: Literal["", "open", "fulfilled", "cancelled", "expired", "removed"] = "",
    page: int = Query(1, ge=1, le=10_000), db: Session = Depends(get_db),
):
    query = db.query(DonorRequest)
    if state:
        query = query.filter(DonorRequest.status == state)
    total = query.count()
    rows = query.order_by(DonorRequest.id.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    counts = {}
    for request_id, contact_state, n in db.query(DonorContact.request_id, DonorContact.status, func.count()).filter(
            DonorContact.request_id.in_([r.id for r in rows])).group_by(DonorContact.request_id, DonorContact.status):
        counts.setdefault(request_id, {})[contact_state] = n
    return {
        "items": [
            {"id": r.id, "status": _shown_status(r), "blood_group": r.blood_group, "units": r.units,
             "hospital": r.hospital, "district": r.district, "needed_on": r.needed_on, "created_at": r.created_at,
             "asked": sum(counts.get(r.id, {}).values()),
             "accepted": sum(counts.get(r.id, {}).get(s, 0) for s in ("accepted", "donated"))}
            for r in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
    }


@admin_router.post("/requests/{request_id}/remove")
def remove_request(
    request_id: int, payload: Reason, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    owner = db.query(DonorRequest.requester_id).filter(DonorRequest.id == request_id).scalar()
    if owner is None:
        raise _missing("Request not found.")
    if owner == admin.id:
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    people = _lock_users(db, owner)
    row = _own_request(db, request_id)
    if row.status != "open":
        raise _conflict(GONE)
    jobs = _end(db, row, "removed", payload.reason)
    notify(db, owner, "blood_request_removed")
    jobs.append(email_job(people.get(owner), "blood_update"))
    audit.record(db, "blood.removed_by_admin", actor=admin, request=request, target_type="donor_request", target_id=row.id)
    db.commit()
    send_later(background, *jobs)
    return {"status": "removed"}


@admin_router.post("/requests/{request_id}/account")
def find_requester(
    request_id: int, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    enforce([(f"admin-view:{admin.id}", 100, HOUR)])
    row = db.get(DonorRequest, request_id)
    if row is None:
        raise _missing("Request not found.")
    audit.record(db, "blood.account_looked_up", actor=admin, request=request, target_type="donor_request", target_id=row.id)
    db.commit()
    return {"account_id": row.requester_id}


@admin_router.get("/reports")
def admin_reports(
    state: Literal["open", "acted", "dismissed"] = "open", page: int = Query(1, ge=1, le=10_000),
    admin: User = Depends(get_admin), db: Session = Depends(get_db),
):
    query = db.query(UserReport).filter(UserReport.status == state)
    total = query.count()
    rows = query.order_by(UserReport.id).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    about = [r.about_id for r in rows]
    # Counts different people, so one angry person cannot make a pile of complaints.
    against = dict(db.query(UserReport.about_id, func.count(func.distinct(UserReport.reporter_id))).filter(
        UserReport.about_id.in_(about)).group_by(UserReport.about_id).all())
    suspended = {i for (i,) in db.query(User.id).filter(User.id.in_(about), User.suspended_at.isnot(None))}
    notes = dict(db.query(DonorRequest.id, DonorRequest.note).filter(
        DonorRequest.id.in_([r.request_id for r in rows if r.request_id]), DonorRequest.note.isnot(None)).all())
    return {
        "items": [
            {"id": r.id, "kind": r.kind, "details": r.details, "status": r.status, "created_at": r.created_at,
             "reporter_id": r.reporter_id, "about_id": r.about_id, "request_id": r.request_id,
             "request_note": notes.get(r.request_id), "people_reporting": against.get(r.about_id, 0),
             "about_suspended": r.about_id in suspended, "involves_me": admin.id in (r.about_id, r.reporter_id)}
            for r in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
    }


@admin_router.post("/reports/{report_id}/handle")
def handle_report(
    report_id: int, payload: Handled, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    report = db.query(UserReport).filter(UserReport.id == report_id).with_for_update().first()
    if report is None:
        raise _missing("Report not found.")
    if admin.id in (report.about_id, report.reporter_id):
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    if report.status != "open":
        raise _conflict("This report was already handled.")
    report.status, report.handled_by, report.handled_at = payload.result, admin.id, now()
    if report.reporter_id:
        notify(db, report.reporter_id, "report_handled")
    audit.record(db, "report.handled", actor=admin, request=request, target_type="user", target_id=report.about_id,
                 result=payload.result)
    db.commit()
    return {"status": report.status}
