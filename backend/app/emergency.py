"""Ambulance directory and a patient's own emergency contacts.

Patients see a provider only after an admin checked it, and only while that check is recent. The app
never says that an ambulance is free, on its way, or where it is now: it does not know. Examples for
demonstrations live in the same table, but the database refuses them a phone number or a check mark.
"""

import math
import re
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit, data_service
from app.admin import PAGE_SIZE, _like, _pages, changing_admin, get_admin
from app.booking import now
from app.database import ReleasingRoute, get_db
from app.doctor import ContactDetails, _required, changing_user
from app.models import AmbulanceProvider, EmergencyContact, User
from app.rate_limit import MINUTE, client_ip, enforce
from app.schemas import MessageResponse
from app.security import get_current_user

CHECK_DUE = timedelta(days=90)
CHECK_LOST = timedelta(days=180)  # after this patients no longer see it
MAX_CONTACTS = 3
NEAR_KM = 100
LISTED = 50

router = APIRouter(prefix="/api", route_class=ReleasingRoute)
admin_router = APIRouter(prefix="/api/admin/ambulances", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _missing(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _phone(value: str) -> str:
    """A mobile, a landline with its area code, or a short number such as 10678."""
    digits = re.sub(r"[\s().-]", "", value)
    if re.fullmatch(r"(?:\+?880|0)1[3-9][0-9]{8}", digits):
        return ContactDetails.bangladesh_mobile(digits)
    if re.fullmatch(r"0[2-9][0-9]{6,9}", digits) or re.fullmatch(r"(?:1[0-9]{4}|09[0-9]{9})", digits):
        return digits
    raise ValueError("Please enter a valid Bangladesh phone number.")


# --- For everyone, also without an account: this is needed in an emergency. ---
def _state(p: AmbulanceProvider) -> str:
    if p.is_demo:
        return "demo"
    if p.verified_at is None:
        return "unchecked"
    age = now() - p.verified_at
    return "verified" if age <= CHECK_DUE else "due" if age <= CHECK_LOST else "outdated"


def _distance_km(lat: float, lon: float, p: AmbulanceProvider) -> float | None:
    if p.latitude is None:
        return None
    a, b = math.radians(lat), math.radians(p.latitude)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(p.longitude - lon) / 2) ** 2
    return 6371 * 2 * math.asin(min(1.0, math.sqrt(h)))


def _public(p: AmbulanceProvider, distance: float | None = None) -> dict:
    return {
        "id": p.id, "name": p.name, "phone": p.phone, "service_area": p.service_area, "division": p.division,
        "district": p.district, "area": p.area, "address": p.address, "latitude": p.latitude, "longitude": p.longitude,
        "state": _state(p), "verified_at": p.verified_at, "verified_how": p.verified_how,
        "distance_km": None if distance is None else round(distance, 1),
    }


@router.get("/ambulances/places")
def places(request: Request):
    enforce([(f"ambulance-ip:{client_ip(request)}", 60, MINUTE)])
    return data_service.blood_places()


class AmbulanceSearch(BaseModel):
    """In the body, so that a location is never written to an address or a server log."""

    division: str = Field(default="", max_length=100)
    district: str = Field(default="", max_length=100)
    area: str = Field(default="", max_length=60)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def whole_place(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Your location is not complete. Please try again.")
        return self


@router.post("/ambulances/search")
def search(payload: AmbulanceSearch, request: Request, db: Session = Depends(get_db)):
    """Nothing about the search is stored."""
    enforce([(f"ambulance-ip:{client_ip(request)}", 60, MINUTE)])
    rows = db.query(AmbulanceProvider).filter(
        AmbulanceProvider.is_demo.is_(False), AmbulanceProvider.verified_at > now() - CHECK_LOST)
    total = rows.count()
    for column, value in ((AmbulanceProvider.division, payload.division), (AmbulanceProvider.district, payload.district)):
        if value.strip():
            rows = rows.filter(column == value.strip())
    if payload.area.strip():
        term = _like(payload.area.strip())
        rows = rows.filter(or_(*(c.ilike(term, escape="\\") for c in (
            AmbulanceProvider.area, AmbulanceProvider.service_area, AmbulanceProvider.address))))
    if payload.latitude is not None:
        near = [(p, _distance_km(payload.latitude, payload.longitude, p)) for p in rows.limit(2000)]
        near = sorted((x for x in near if x[1] is not None and x[1] <= NEAR_KM), key=lambda x: (x[1], x[0].id))
        items = [_public(p, d) for p, d in near[:LISTED]]
    else:
        items = [_public(p) for p in rows.order_by(
            AmbulanceProvider.district, AmbulanceProvider.name, AmbulanceProvider.id).limit(LISTED)]
    demo = db.query(AmbulanceProvider).filter(AmbulanceProvider.is_demo.is_(True)).order_by(AmbulanceProvider.id).limit(10)
    return {"items": items, "listed_total": total, "demo": [_public(p) for p in demo]}


# --- Admins ---
class ProviderDetails(BaseModel):
    name: str = Field(..., max_length=150)
    phone: str = Field(..., max_length=30)
    service_area: str = Field(..., max_length=300)
    division: str = Field(..., max_length=100)
    district: str = Field(..., max_length=100)
    area: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=300)
    latitude: float | None = Field(default=None, ge=20, le=27)
    longitude: float | None = Field(default=None, ge=88, le=93)

    @field_validator("name", "service_area")
    @classmethod
    def has_text(cls, v: str) -> str:
        return _required(v, 3)

    @field_validator("area", "address")
    @classmethod
    def maybe_text(cls, v: str | None) -> str | None:
        return _required(v, 2) if v and v.strip() else None

    @field_validator("phone")
    @classmethod
    def real_number(cls, v: str) -> str:
        return _phone(v)

    @model_validator(mode="after")
    def known_place(self):
        if self.district not in data_service.blood_places().get(self.division, []):
            raise ValueError("Please choose a division and district from the list.")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Please enter both latitude and longitude, or neither.")
        return self


class ProviderChange(ProviderDetails):
    version: int


class Checked(BaseModel):
    version: int
    how: Literal["called", "visited", "official"]
    confirmed: Literal[True]


CHANGED = "This provider has changed since you opened it. Please check it again."
TWICE = "This phone number is already in the list for this district."


def _for_admin(p: AmbulanceProvider) -> dict:
    return {**_public(p), "version": p.version, "updated_at": p.updated_at}


@admin_router.get("")
def admin_list(
    q: str = Query("", max_length=100), state: Literal["", "verified", "due", "outdated", "unchecked", "demo"] = "",
    page: int = Query(1, ge=1, le=10_000), db: Session = Depends(get_db),
):
    at, real = AmbulanceProvider.verified_at, AmbulanceProvider.is_demo.is_(False)
    states = {
        "verified": real & (at >= now() - CHECK_DUE), "due": real & (at < now() - CHECK_DUE) & (at >= now() - CHECK_LOST),
        "outdated": real & (at < now() - CHECK_LOST), "unchecked": real & at.is_(None), "demo": AmbulanceProvider.is_demo.is_(True),
    }
    counts = {name: db.query(func.count()).select_from(AmbulanceProvider).filter(rule).scalar() for name, rule in states.items()}
    rows = db.query(AmbulanceProvider)
    if state:
        rows = rows.filter(states[state])
    if q.strip():
        term = _like(q.strip())
        rows = rows.filter(or_(*(c.ilike(term, escape="\\") for c in (
            AmbulanceProvider.name, AmbulanceProvider.phone, AmbulanceProvider.district, AmbulanceProvider.service_area))))
    total = rows.count()
    return {"items": [_for_admin(p) for p in rows.order_by(AmbulanceProvider.id.desc())
                      .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)],
            "counts": counts, "total": total, "page": page, "total_pages": _pages(total)}


def _save(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict(TWICE) from exc


def _locked(db: Session, provider_id: int, version: int | None) -> AmbulanceProvider:
    row = db.query(AmbulanceProvider).filter_by(id=provider_id).populate_existing().with_for_update().first()
    if row is None:
        raise _missing("Provider not found.")
    if version is not None and row.version != version:
        raise _conflict(CHANGED)
    return row


@admin_router.post("", status_code=status.HTTP_201_CREATED)
def add(payload: ProviderDetails, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """Not shown to patients until it is checked, in a separate step."""
    row = AmbulanceProvider(**payload.model_dump(), version=1)
    db.add(row)
    _save(db)
    audit.record(db, "ambulance.added", actor=admin, request=request, target_type="ambulance", target_id=row.id)
    db.commit()
    db.refresh(row)
    return _for_admin(row)


@admin_router.put("/{provider_id}")
def change(provider_id: int, payload: ProviderChange, request: Request,
           admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """Any change removes the check mark: what was checked is no longer what is shown."""
    row = _locked(db, provider_id, payload.version)
    if row.is_demo:
        raise _conflict("An example cannot be changed into a real provider. Please add a new one.")
    changed = sorted(k for k, v in payload.model_dump(exclude={"version"}).items() if getattr(row, k) != v)
    if not changed:
        raise _conflict("Nothing was changed.")
    for field in changed:
        setattr(row, field, getattr(payload, field))
    row.verified_at = row.verified_how = None
    row.version, row.updated_at = row.version + 1, now()
    _save(db)
    audit.record(db, "ambulance.changed", actor=admin, request=request, target_type="ambulance", target_id=row.id, fields=changed)
    db.commit()
    return _for_admin(row)


@admin_router.post("/{provider_id}/verify")
def verify(provider_id: int, payload: Checked, request: Request,
           admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    row = _locked(db, provider_id, payload.version)
    if row.is_demo:
        raise _conflict("An example can never be verified.")
    row.verified_at, row.verified_how = now(), payload.how
    row.version, row.updated_at = row.version + 1, now()
    audit.record(db, "ambulance.verified", actor=admin, request=request, target_type="ambulance", target_id=row.id, how=payload.how)
    db.commit()
    return _for_admin(row)


class Version(BaseModel):
    version: int


@admin_router.post("/{provider_id}/unverify")
def unverify(provider_id: int, payload: Version, request: Request,
             admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """Hides it from patients at once."""
    row = _locked(db, provider_id, payload.version)
    if row.verified_at is None:
        raise _conflict("Nothing was changed.")
    row.verified_at = row.verified_how = None
    row.version, row.updated_at = row.version + 1, now()
    audit.record(db, "ambulance.unverified", actor=admin, request=request, target_type="ambulance", target_id=row.id)
    db.commit()
    return _for_admin(row)


@admin_router.delete("/{provider_id}", response_model=MessageResponse)
def remove(provider_id: int, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    row = _locked(db, provider_id, None)
    audit.record(db, "ambulance.removed", actor=admin, request=request, target_type="ambulance", target_id=row.id)
    db.delete(row)
    db.commit()
    return MessageResponse(message="The provider was removed.")


DEMO = (("DEMO Ambulance One", "Dhaka", "Dhaka"), ("DEMO Ambulance Two", "Dhaka", "Narayanganj"),
        ("DEMO Ambulance Three", "Chattogram", "Chattogram"))


@admin_router.put("/demo/{wanted}", response_model=MessageResponse)
def demo_examples(wanted: Literal["on", "off"], request: Request,
                  admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """Examples for a demonstration. They have no number, no address and no check mark."""
    db.execute(text("SELECT pg_advisory_xact_lock(7209)"))
    db.query(AmbulanceProvider).filter(AmbulanceProvider.is_demo.is_(True)).delete(synchronize_session=False)
    if wanted == "on":
        known = data_service.blood_places()
        for name, division, district in DEMO:
            if district in known.get(division, []):
                db.add(AmbulanceProvider(is_demo=True, name=name, service_area="Example only", division=division, district=district))
    audit.record(db, "ambulance.demo_added" if wanted == "on" else "ambulance.demo_removed", actor=admin, request=request,
                 target_type="ambulance", target_id=None)
    db.commit()
    return MessageResponse(message="The examples were added." if wanted == "on" else "The examples were removed.")


# --- A patient's own emergency contacts ---
class NewContact(BaseModel):
    name: str = Field(..., max_length=80)
    phone: str = Field(..., max_length=30)

    @field_validator("name")
    @classmethod
    def has_name(cls, v: str) -> str:
        return _required(v, 2)

    @field_validator("phone")
    @classmethod
    def mobile(cls, v: str) -> str:
        return ContactDetails.bangladesh_mobile(v)


def _contacts(db: Session, user_id: int) -> list[dict]:
    rows = db.query(EmergencyContact).filter(EmergencyContact.user_id == user_id).order_by(EmergencyContact.id)
    return [{"id": c.id, "name": c.name, "phone": c.phone} for c in rows]


@router.get("/emergency-contacts")
def my_contacts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"items": _contacts(db, user.id), "most": MAX_CONTACTS}


@router.post("/emergency-contacts", status_code=status.HTTP_201_CREATED)
def add_contact(payload: NewContact, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    db.execute(text("SELECT pg_advisory_xact_lock(7210, :id)"), {"id": user.id})
    mine = _contacts(db, user.id)
    if len(mine) >= MAX_CONTACTS:
        raise _conflict("You can save up to 3 emergency contacts.")
    if any(c["phone"] == payload.phone for c in mine):
        raise _conflict("This number is already in your emergency contacts.")
    db.add(EmergencyContact(user_id=user.id, **payload.model_dump()))
    db.commit()
    return {"items": _contacts(db, user.id), "most": MAX_CONTACTS}


@router.delete("/emergency-contacts/{contact_id}")
def remove_contact(contact_id: int, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    gone = db.query(EmergencyContact).filter_by(id=contact_id, user_id=user.id).delete(synchronize_session=False)
    db.commit()
    if not gone:
        raise _missing("Contact not found.")
    return {"items": _contacts(db, user.id), "most": MAX_CONTACTS}


def export_data(db: Session, user_id: int) -> dict:
    return {"emergency_contacts": [{k: c[k] for k in ("name", "phone")} for c in _contacts(db, user_id)]}
