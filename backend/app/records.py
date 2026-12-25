"""Medical records: a patient's own files, and permissions for one verified doctor at a time.

Every route looks a record up together with its owner, so another person's number is simply "not found".
Admins have no route here: they see only totals, see `admin_router`.
"""

import re
import unicodedata
import zipfile
from datetime import date, timedelta
from tempfile import SpooledTemporaryFile
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app import audit, record_store
from app.admin import PAGE_SIZE, _pages, changing_admin, get_admin
from app.blood import today
from app.booking import notify, now, visible_doctors
from app.config import settings
from app.database import ReleasingRoute, get_db, release
from app.doctor import _required, changing_user, get_verified_doctor
from app.image_safety import UnsafeImageError, sanitize_upload
from app.models import (
    Appointment, DoctorProfile, LabReading, MedicalRecord, Prescription, RecordFile, RecordShare, SiteSetting, User,
)
from app.pdf_safety import PdfBusyError, UnsafePdfError, check_pdf, page_picture
from app.rate_limit import DAY, HOUR, MINUTE, enforce
from app.record_store import RecordUnreadable, ScannerError, seal, seal_json, unseal, unseal_json
from app.schemas import MessageResponse
from app.security import get_current_user, utc_now

CATEGORIES = ("lab_report", "prescription", "scan", "discharge", "vaccination", "bill", "other")
SERVICES = {"records": "records_open", "lab_ai": "lab_ai_open", "prescriptions": "prescriptions_open"}
MAX_FILE = 5 * 1024 * 1024
MAX_RECORDS = 100
MAX_TOTAL = 60 * 1024 * 1024
MAX_LIVE_SHARES = 50
FORGET_SHARES = timedelta(days=90)
MEDIA = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
# A file opened from here can never run anything or be read by another website.
PRIVATE = {
    "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; sandbox", "Cross-Origin-Resource-Policy": "same-site",
}

NOT_FOUND = "Record not found."
CLOSED = "Medical records are not open right now."
UNREADABLE = "This record cannot be opened right now. Please contact support."

router = APIRouter(prefix="/api/records", route_class=ReleasingRoute)
doctor_router = APIRouter(prefix="/api/doctor/shared-records", route_class=ReleasingRoute)
admin_router = APIRouter(prefix="/api/admin/health", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _missing(detail: str = NOT_FOUND) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def unreadable() -> HTTPException:
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNREADABLE)


def service_open(db: Session, name: str) -> bool:
    """Closed until the key is set AND an admin opens it."""
    if not settings.records_enabled:
        return False
    setting = db.get(SiteSetting, SERVICES[name], populate_existing=True)
    return setting is not None and setting.value is True


# --- Input ---
class Details(BaseModel):
    category: Literal["lab_report", "prescription", "scan", "discharge", "vaccination", "bill", "other"]
    title: str = Field(..., max_length=120)
    record_date: date
    hospital: str | None = Field(default=None, max_length=150)
    doctor: str | None = Field(default=None, max_length=150)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def has_title(cls, v: str) -> str:
        return _required(v, 2)

    @field_validator("hospital", "doctor", "note")
    @classmethod
    def clean(cls, v: str | None) -> str | None:
        return _required(v, 1) if v and v.strip() else None

    @field_validator("record_date")
    @classmethod
    def not_ahead(cls, v: date) -> date:
        if not date(1900, 1, 1) <= v <= today():
            raise ValueError("Please enter the date on the document. It cannot be in the future.")
        return v


class NewShare(BaseModel):
    record_ids: list[UUID] = Field(..., min_length=1, max_length=20)
    doctor_id: int
    purpose: Literal["appointment", "second_opinion", "ongoing_care"]
    days: Literal[1, 7, 30]
    consent: Literal[True]


class Switch(BaseModel):
    service: Literal["records", "lab_ai", "prescriptions"]
    open: bool


def _safe_name(name: str | None, kind: str) -> str:
    """Only letters of any language, digits and a few signs. Never a path, and always the true ending."""
    stem = re.split(r"[\\/]", name or "")[-1].rsplit(".", 1)[0]
    # "M" are the vowel signs of Bangla and similar scripts.
    stem = "".join(c for c in unicodedata.normalize("NFC", stem) if c.isalnum() or c in " -_" or unicodedata.category(c)[0] == "M")
    stem = stem.strip(" -_")[:60]
    return f"{stem or 'document'}.{kind}"


# --- Reading one's own records ---
def own_record(db: Session, user_id: int, record_id: UUID, lock: bool = False) -> MedicalRecord:
    query = db.query(MedicalRecord).filter(MedicalRecord.id == record_id, MedicalRecord.patient_id == user_id)
    row = (query.populate_existing().with_for_update() if lock else query).first()
    if row is None:
        raise _missing()
    return row


def details_of(row: MedicalRecord) -> dict:
    return unseal_json(row.details, "record", row.patient_id, row.id)


def _seal_details(row: MedicalRecord, details: dict) -> None:
    row.details = seal_json(details, "record", row.patient_id, row.id)


def file_of(db: Session, row: MedicalRecord, part: str) -> bytes:
    encrypted = db.query(RecordFile.encrypted).filter(
        RecordFile.record_id == row.id, RecordFile.part == part).scalar()
    release(db)
    if encrypted is None:
        raise _missing()
    try:
        return unseal(encrypted, "file", row.patient_id, row.id, part)
    except RecordUnreadable as exc:
        raise unreadable() from exc


def picture_of(db: Session, row: MedicalRecord, page: int) -> bytes:
    """A page as a plain picture. Nothing hidden in the patient's file reaches the viewer."""
    if not 1 <= page <= row.pages:
        raise _missing()
    if row.file_type != "pdf":
        return file_of(db, row, "view")
    data = file_of(db, row, "original")
    try:
        return page_picture(data, page)
    except PdfBusyError as exc:
        raise HTTPException(status_code=503, detail="The service is busy right now. Please try again in a minute.") from exc
    except UnsafePdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _out(row: MedicalRecord, has_reading: bool = False, live_shares: int = 0) -> dict:
    base = {
        "id": row.id, "category": row.category, "file_type": row.file_type, "pages": row.pages, "size": row.size,
        "uploaded_at": row.created_at, "has_reading": has_reading, "shared_with": live_shares,
    }
    try:
        return {**base, "readable": True, **details_of(row)}
    except RecordUnreadable:
        return {**base, "readable": False, "title": None, "record_date": None, "hospital": None, "doctor": None,
                "note": None, "file_name": None}


def _live(query):
    return query.filter(RecordShare.revoked_at.is_(None), RecordShare.expires_at > func.now())


def _used(db: Session, user_id: int) -> tuple[int, int]:
    count, size = db.query(func.count(), func.coalesce(func.sum(MedicalRecord.size), 0)).filter(
        MedicalRecord.patient_id == user_id).one()
    return count, int(size)


@router.get("")
def list_records(
    category: str = Query("", max_length=20), q: str = Query("", max_length=100),
    hospital: str = Query("", max_length=150), doctor: str = Query("", max_length=150),
    first: date | None = None, last: date | None = None, page: int = Query(1, ge=1, le=100),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Names are encrypted, so filtering happens here on the patient's own, at most 100, records."""
    rows = db.query(MedicalRecord).filter(MedicalRecord.patient_id == user.id).order_by(
        MedicalRecord.created_at.desc(), MedicalRecord.id).all()
    read = {i for (i,) in db.query(LabReading.record_id).join(
        MedicalRecord, MedicalRecord.id == LabReading.record_id).filter(MedicalRecord.patient_id == user.id)}
    shares = dict(_live(db.query(RecordShare.record_id, func.count())).filter(
        RecordShare.patient_id == user.id).group_by(RecordShare.record_id).all())
    is_open, lab_open = service_open(db, "records"), service_open(db, "lab_ai")
    count, size = _used(db, user.id)
    release(db)
    items = [_out(r, r.id in read, shares.get(r.id, 0)) for r in rows]
    names = lambda key: sorted({i[key] for i in items if i[key]})  # noqa: E731
    choices = {"hospitals": names("hospital"), "doctors": names("doctor")}
    words = q.casefold().split()

    def fits(i: dict) -> bool:
        everything = " ".join(str(i[k] or "") for k in ("title", "hospital", "doctor", "note", "file_name")).casefold()
        day = i["record_date"] or ""
        return (
            (not category or i["category"] == category) and all(w in everything for w in words)
            and (not hospital or i["hospital"] == hospital) and (not doctor or i["doctor"] == doctor)
            and (first is None or day >= first.isoformat()) and (last is None or (day and day <= last.isoformat()))
        )

    found = [i for i in items if fits(i)]
    found.sort(key=lambda i: i["record_date"] or "", reverse=True)
    return {
        "open": is_open, "lab_ai_open": is_open and lab_open, "email_verified": user.email_verified,
        "items": found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], "total": len(found), "page": page,
        "total_pages": _pages(len(found)), **choices,
        "used": {"records": count, "bytes": size, "max_records": MAX_RECORDS, "max_bytes": MAX_TOTAL},
    }


# --- Adding ---
def _may_add(db: Session, user: User) -> None:
    if not service_open(db, "records"):
        raise _conflict(CLOSED)
    if not user.email_verified:
        raise _conflict("Please confirm your email address first.")


def _has_room(db: Session, user_id: int, more: int) -> None:
    count, size = _used(db, user_id)
    if count >= MAX_RECORDS or size + more > MAX_TOTAL:
        raise _conflict("Your record space is full. Please delete records that you no longer need.")
    everything = db.query(func.coalesce(func.sum(MedicalRecord.size), 0)).scalar()
    if everything + more > settings.RECORDS_TOTAL_MB * 1024 * 1024:
        raise HTTPException(status_code=503, detail="New records cannot be stored right now. Please contact support.")


def _kind(data: bytes) -> str:
    """Decided by the content. The name and the type that the browser sends are not trusted."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    raise HTTPException(status_code=400, detail="Please choose a PDF, JPEG, PNG or WebP file.")


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_record(
    file: UploadFile = File(...), category: str = Form(..., max_length=20), title: str = Form(..., max_length=200),
    record_date: str = Form(..., max_length=20), hospital: str = Form("", max_length=300),
    doctor: str = Form("", max_length=300), note: str = Form("", max_length=1000),
    user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    try:
        details = Details(category=category, title=title, record_date=record_date, hospital=hospital, doctor=doctor, note=note)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=[
            {"type": e["type"], "loc": ["body", *e["loc"]], "msg": e["msg"]} for e in exc.errors()]) from exc
    enforce([(f"record-add:{user.id}", 30, HOUR), (f"record-add-day:{user.id}", 60, DAY)])
    await run_in_threadpool(_ready, db, user)
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(status_code=413, detail="The file is larger than 5 MB.")
    kind = _kind(data)
    try:
        if not await run_in_threadpool(record_store.scan, data):
            await run_in_threadpool(_refused, db, user, "malware")
            raise HTTPException(status_code=400, detail="The virus scanner refused this file.")
        if kind == "pdf":
            pages, view = (await run_in_threadpool(check_pdf, data))["pages"], None
        else:
            pages, view = 1, await sanitize_upload(data)
    except ScannerError as exc:
        raise HTTPException(status_code=503, detail="Files cannot be checked right now. Please try again later.") from exc
    except PdfBusyError as exc:
        raise HTTPException(status_code=503, detail="The service is busy right now. Please try again in a minute.") from exc
    except (UnsafePdfError, UnsafeImageError) as exc:
        await run_in_threadpool(_refused, db, user, "unsafe")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await run_in_threadpool(_store, db, user, details, _safe_name(file.filename, kind), kind, pages, data, view)


def _ready(db: Session, user: User) -> None:
    _may_add(db, user)
    _has_room(db, user.id, 1)
    release(db)


def _refused(db: Session, user: User, why: str) -> None:
    audit.record(db, "record.file_refused", actor=user, target_type="user", target_id=user.id, why=why)
    db.commit()


def _store(db, user, details: Details, name: str, kind: str, pages: int, data: bytes, view: bytes | None) -> dict:
    size = len(data) + len(view or b"")
    db.execute(text("SELECT pg_advisory_xact_lock(7207, 0)"))  # uploads count the space one after another
    if db.query(User.id).filter(User.id == user.id).with_for_update(read=True).first() is None:
        raise _missing()
    _may_add(db, user)
    _has_room(db, user.id, size)
    row = MedicalRecord(id=uuid4(), patient_id=user.id, category=details.category, file_type=kind, pages=pages, size=size,
                        created_at=now(), updated_at=now())
    _seal_details(row, {**details.model_dump(mode="json", exclude={"category"}), "file_name": name})
    db.add(row)
    db.flush()
    for part, content in (("original", data), ("view", view)):
        if content is not None:
            db.add(RecordFile(record_id=row.id, part=part, encrypted=seal(content, "file", user.id, row.id, part)))
    audit.record(db, "record.added", actor=user, target_type="record", target_id=row.id)
    db.commit()
    return _out(row)


@router.put("/{record_id}")
def change_record(
    record_id: UUID, payload: Details, user: User = Depends(changing_user), db: Session = Depends(get_db),
):
    """Changes only the description. The uploaded file always stays as it was sent."""
    row = own_record(db, user.id, record_id, lock=True)
    if not settings.records_enabled:
        raise unreadable()
    if row.category == "lab_report" != payload.category and db.get(LabReading, row.id):
        raise _conflict("Please delete the values read from this report before you change its category.")
    try:
        name = details_of(row)["file_name"]
    except RecordUnreadable as exc:
        raise unreadable() from exc
    row.category, row.updated_at = payload.category, now()
    _seal_details(row, {**payload.model_dump(mode="json", exclude={"category"}), "file_name": name})
    db.commit()
    return _out(row)


@router.delete("/{record_id}", response_model=MessageResponse)
def delete_record(record_id: UUID, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """Works even while the service is closed. The file, its shares, values and explanations go with it."""
    row = own_record(db, user.id, record_id, lock=True)
    audit.record(db, "record.deleted", actor=user, target_type="record", target_id=row.id)
    db.query(MedicalRecord).filter(MedicalRecord.id == row.id).delete(synchronize_session=False)
    db.commit()
    return MessageResponse(message="The record was deleted for good.")


@router.get("/{record_id}/pages/{page}")
def see_page(record_id: UUID, page: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    enforce([(f"record-see:{user.id}", 60, MINUTE), (f"record-see-day:{user.id}", 1500, DAY)])
    row = own_record(db, user.id, record_id)
    return Response(picture_of(db, row, page), media_type="image/jpeg", headers=PRIVATE)


def _attachment(name: str) -> dict:
    from urllib.parse import quote

    plain = re.sub(r"[^A-Za-z0-9 ._-]", "_", name)
    return {**PRIVATE, "Content-Disposition": f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name)}"}


@router.get("/{record_id}/file")
def download_record(record_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Exactly the file that was uploaded, for its owner only."""
    enforce([(f"record-get:{user.id}", 30, MINUTE), (f"record-get-day:{user.id}", 300, DAY)])
    row = own_record(db, user.id, record_id)
    data = file_of(db, row, "original")
    try:
        name = details_of(row)["file_name"]
    except RecordUnreadable as exc:
        raise unreadable() from exc
    audit.record(db, "record.downloaded", actor=user, target_type="record", target_id=row.id)
    db.commit()
    return Response(data, media_type=MEDIA[row.file_type], headers=_attachment(name))


@router.get("/all/files")
def download_everything(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All original files in one ZIP. One file at a time is held in memory."""
    enforce([(f"record-zip:{user.id}", 3, HOUR), ("record-zip", 20, HOUR)])
    rows = db.query(MedicalRecord).filter(MedicalRecord.patient_id == user.id).order_by(MedicalRecord.created_at).all()
    if not rows:
        raise _missing("You have no records.")
    pile = SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    with zipfile.ZipFile(pile, "w", zipfile.ZIP_STORED) as box:
        for number, row in enumerate(rows, 1):
            try:
                name = details_of(row)["file_name"]
            except RecordUnreadable as exc:
                raise unreadable() from exc
            box.writestr(f"{number:03d} {name}", file_of(db, row, "original"))
    audit.record(db, "record.all_downloaded", actor=user, target_type="user", target_id=user.id, count=len(rows))
    db.commit()
    pile.seek(0)

    def pieces():
        with pile:
            while piece := pile.read(256 * 1024):
                yield piece

    return StreamingResponse(pieces(), media_type="application/zip", headers=_attachment("medinexa-records.zip"))


# --- Sharing ---
def _doctor_choices(db: Session, user_id: int) -> dict[int, DoctorProfile]:
    """Verified doctors that this patient has a visit with, or who let patients see their profile."""
    visited = db.query(Appointment.doctor_id).filter(
        Appointment.patient_id == user_id, Appointment.status.in_(("requested", "confirmed", "completed")))
    known = db.query(DoctorProfile).join(User, User.id == DoctorProfile.user_id).filter(
        User.role == "doctor", User.suspended_at.is_(None), DoctorProfile.status == "approved",
        or_(DoctorProfile.user_id.in_(visited), DoctorProfile.user_id.in_(
            visible_doctors(db).with_entities(DoctorProfile.user_id))),
        DoctorProfile.user_id != user_id)
    return {p.user_id: p for p in known.order_by(DoctorProfile.full_name)}


@router.get("/sharing/doctors")
def doctors_to_share_with(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": i, "name": p.full_name, "specialization": p.specialization, "workplace": p.workplace}
            for i, p in _doctor_choices(db, user.id).items()]


@router.get("/sharing/list")
def my_shares(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(RecordShare, MedicalRecord, DoctorProfile.full_name)
        .join(MedicalRecord, MedicalRecord.id == RecordShare.record_id)
        .outerjoin(DoctorProfile, DoctorProfile.user_id == RecordShare.doctor_id)
        .filter(RecordShare.patient_id == user.id).order_by(RecordShare.consent_at.desc()).limit(200).all()
    )
    release(db)
    return [
        {"id": s.id, "record_id": r.id, "title": _out(r)["title"], "doctor_name": name, "purpose": s.purpose,
         "shared_at": s.consent_at, "expires_at": s.expires_at,
         "state": "stopped" if s.revoked_at else "ended" if s.expires_at <= now() else "active",
         "opened_at": s.opened_at, "opened_count": s.opened_count}
        for s, r, name in rows
    ]


@router.post("/sharing", status_code=status.HTTP_201_CREATED, response_model=MessageResponse)
def share_records(payload: NewShare, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    if not service_open(db, "records"):
        raise _conflict(CLOSED)
    enforce([(f"record-share:{user.id}", 20, HOUR), (f"record-share-day:{user.id}", 50, DAY)])
    # Both accounts are held, so ending a verification waits for this or goes first.
    db.query(User.id).filter(User.id.in_((user.id, payload.doctor_id))).order_by(User.id).with_for_update(read=True).all()
    if payload.doctor_id not in _doctor_choices(db, user.id):
        raise _conflict("You can share only with a verified doctor from the list.")
    ids = sorted(set(payload.record_ids))
    rows = db.query(MedicalRecord.id).filter(
        MedicalRecord.id.in_(ids), MedicalRecord.patient_id == user.id).order_by(MedicalRecord.id).with_for_update().all()
    if len(rows) != len(ids):
        raise _missing()
    moment = now()
    # Sharing again replaces the old permission, so the new end date is the one that counts.
    db.query(RecordShare).filter(
        RecordShare.record_id.in_(ids), RecordShare.doctor_id == payload.doctor_id, RecordShare.revoked_at.is_(None),
    ).update({RecordShare.revoked_at: moment}, synchronize_session=False)
    if _live(db.query(RecordShare)).filter(RecordShare.patient_id == user.id).count() + len(ids) > MAX_LIVE_SHARES:
        raise _conflict("You are sharing too many records at once. Please stop some of them first.")
    for record_id in ids:
        db.add(RecordShare(id=uuid4(), record_id=record_id, patient_id=user.id, doctor_id=payload.doctor_id, purpose=payload.purpose,
                           consent_at=moment, expires_at=moment + timedelta(days=payload.days), opened_count=0))
        audit.record(db, "record.shared", actor=user, target_type="record", target_id=record_id,
                     doctor=payload.doctor_id, days=payload.days)
    notify(db, payload.doctor_id, "record_shared")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("Please try again.") from exc
    return MessageResponse(message="Shared. You can stop sharing at any time.")


@router.delete("/sharing/{share_id}", response_model=MessageResponse)
def stop_sharing(share_id: UUID, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """Works even while the service is closed."""
    row = db.query(RecordShare).filter(
        RecordShare.id == share_id, RecordShare.patient_id == user.id).with_for_update().first()
    if row is None:
        raise _missing()
    if row.revoked_at is None:
        row.revoked_at = now()
        audit.record(db, "record.sharing_stopped", actor=user, target_type="record", target_id=row.record_id,
                     doctor=row.doctor_id)
        db.commit()
    return MessageResponse(message="Sharing has stopped. This doctor can no longer open the record.")


# --- The doctor's side: only what was shared, only while it is shared ---
def _shared_with(db: Session, doctor_id: int):
    """Checked again on every request, so stopping, expiry or a suspended patient works at once."""
    patient = aliased(User)
    return _live(
        db.query(RecordShare, MedicalRecord, patient.full_name)
        .join(MedicalRecord, MedicalRecord.id == RecordShare.record_id)
        .join(patient, patient.id == RecordShare.patient_id)
    ).filter(RecordShare.doctor_id == doctor_id, patient.suspended_at.is_(None))


@doctor_router.get("")
def shared_with_me(doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db)):
    """The patient's private note and file name are left out."""
    rows = _shared_with(db, doctor.id).order_by(RecordShare.consent_at.desc()).limit(200).all()
    release(db)
    items = []
    for share, record, name in rows:
        shown = _out(record)
        items.append({
            "share_id": share.id, "patient_name": name, "purpose": share.purpose, "shared_at": share.consent_at,
            "expires_at": share.expires_at, "category": record.category, "title": shown["title"],
            "record_date": shown["record_date"], "hospital": shown["hospital"], "doctor": shown["doctor"],
            "pages": record.pages,
        })
    return items


@doctor_router.get("/{share_id}/pages/{page}")
def open_shared(
    share_id: UUID, page: int, request: Request, doctor: User = Depends(get_verified_doctor), db: Session = Depends(get_db),
):
    """One page as a picture. Every opening is recorded, and the patient sees it."""
    enforce([(f"record-shared:{doctor.id}", 60, MINUTE), (f"record-shared-day:{doctor.id}", 1000, DAY)])
    found = _shared_with(db, doctor.id).filter(RecordShare.id == share_id).first()
    if found is None:
        raise _missing("This record is no longer shared with you.")
    share, record, _ = found
    picture = picture_of(db, record, page)
    # Asked again: opening a PDF takes a moment, and the patient may have stopped sharing meanwhile.
    if _shared_with(db, doctor.id).filter(RecordShare.id == share_id).first() is None:
        raise _missing("This record is no longer shared with you.")
    db.query(RecordShare).filter(RecordShare.id == share.id).update(
        {RecordShare.opened_at: func.now(), RecordShare.opened_count: RecordShare.opened_count + 1},
        synchronize_session=False)
    audit.record(db, "record.opened_by_doctor", actor=doctor, request=request, target_type="record",
                 target_id=record.id, page=page)
    db.commit()
    return Response(picture, media_type="image/jpeg", headers=PRIVATE)


# --- Admins: switches and totals. There is no way to a record, a title or a medicine from here. ---
@admin_router.get("")
def totals(db: Session = Depends(get_db)):
    count, size, people = db.query(
        func.count(), func.coalesce(func.sum(MedicalRecord.size), 0), func.count(func.distinct(MedicalRecord.patient_id))).one()
    return {
        "key_set": settings.records_enabled, "scanner_set": bool(settings.CLAMAV_HOST),
        **{f"{name}_open": service_open(db, name) for name in SERVICES},
        "records": count, "patients": people, "megabytes": round(int(size) / 1024 / 1024, 1),
        "max_megabytes": settings.RECORDS_TOTAL_MB,
        "shares": _live(db.query(RecordShare)).count(),
        "prescriptions": db.query(Prescription).count(),
    }


@admin_router.put("/switch")
def switch(payload: Switch, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    if payload.open and not settings.records_enabled:
        raise _conflict("Set RECORDS_ENCRYPTION_KEY on the server first. The deployment guide explains how.")
    db.merge(SiteSetting(key=SERVICES[payload.service], value=payload.open, updated_at=utc_now()))
    audit.record(db, "health.opened" if payload.open else "health.closed", actor=admin, request=request,
                 target_type=payload.service, target_id=None)
    db.commit()
    return totals(db)


# --- Leaving, forgetting, downloading ---
def clean_up(db: Session) -> None:
    """Ended permissions are forgotten after 90 days."""
    old = now() - FORGET_SHARES
    db.query(RecordShare).filter(or_(RecordShare.expires_at < old, RecordShare.revoked_at < old)).delete(
        synchronize_session=False)
    db.commit()


def export_data(db: Session, user_id: int) -> dict:
    """For "Download my data". The files themselves come from "Download all my files"."""
    from app.lab import reading_of

    rows = db.query(MedicalRecord).filter(MedicalRecord.patient_id == user_id).order_by(MedicalRecord.created_at).all()
    readings = {r.record_id: r for r in db.query(LabReading).filter(LabReading.record_id.in_([r.id for r in rows]))}
    return {
        "medical_records": [
            {**{k: v for k, v in _out(r).items() if k not in ("has_reading", "shared_with")},
             "lab_reading": reading_of(r, readings[r.id]) if r.id in readings else None}
            for r in rows
        ],
        "record_shares": [
            {"record_id": s.record_id, "doctor_name": name, "purpose": s.purpose, "shared_at": s.consent_at,
             "expires_at": s.expires_at, "stopped_at": s.revoked_at, "opened_count": s.opened_count}
            for s, name in db.query(RecordShare, DoctorProfile.full_name).outerjoin(
                DoctorProfile, DoctorProfile.user_id == RecordShare.doctor_id)
            .filter(RecordShare.patient_id == user_id).order_by(RecordShare.consent_at)
        ],
    }
