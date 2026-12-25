"""Doctor verification for admins. A person decides; nothing is approved automatically."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.booking import cancel_future, notify, place_changed, send_later, stop_public
from app.admin import PAGE_SIZE, Reason, _pages, changing_admin, get_admin
from app.config import settings
from app.database import ReleasingRoute, get_db, release
from app.doctor import BMDC_TAKEN, REVIEWED_FIELDS, documents_out, locked_profile, profile_out
from app.document_store import DocumentUnreadable, KINDS, decrypt, purge_old
from app.mailer import send_link_email
from app.models import DoctorDocument, DoctorProfile, User
from app.rate_limit import HOUR, enforce
from app.security import utc_now

router = APIRouter(prefix="/api/admin/doctors", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


class Approval(BaseModel):
    """The admin states that each check was really done, on the version they were shown."""

    version: int
    checked_bmdc: Literal[True]
    checked_identity: Literal[True]
    checked_qualifications: Literal[True]


class Decision(Reason):
    version: int


class ChangeApproval(BaseModel):
    version: int
    checked_changes: Literal[True]


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _open(db: Session, user_id: int, admin: User, version: int) -> tuple[DoctorProfile, User]:
    if user_id == admin.id:
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    # key_share lets the applicant's own writes finish, so the two can never wait for each other.
    user = db.query(User).filter(User.id == user_id).populate_existing().with_for_update(key_share=True).first()
    profile = locked_profile(db, user_id) if user else None
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if profile.version != version:
        raise _conflict("This application has changed since you opened it. Please open it again.")
    return profile, user


def _decided(profile: DoctorProfile, admin: User, reason: str | None = None) -> None:
    profile.reviewed_at = profile.updated_at = utc_now()
    profile.reviewed_by, profile.decision_reason = admin.id, reason


def _tell(background: BackgroundTasks, user: User) -> None:
    # The email only says that there is news. The decision itself is shown after sign-in.
    if settings.email_enabled and user.email_verified:
        background.add_task(send_link_email, user.email, "doctor_update", f"{settings.FRONTEND_ORIGIN}/login")


def _out(db: Session, profile: DoctorProfile, user: User) -> dict:
    out = {
        **profile_out(profile), "user_id": user.id, "account_name": user.full_name, "email": user.email,
        "email_verified": user.email_verified, "suspended": user.suspended_at is not None,
        "documents": documents_out(db, user.id),
    }
    release(db)  # the email is sent after this, and can be slow
    return out


@router.get("")
def applications(
    state: Literal["pending", "changes", "approved", "rejected", "revoked"] = "pending",
    page: int = Query(1, ge=1, le=10_000),
    db: Session = Depends(get_db),
):
    purge_old(db)
    query = db.query(DoctorProfile)
    if state == "changes":
        query = query.filter(DoctorProfile.status == "approved", DoctorProfile.pending_changes.isnot(None))
    else:
        query = query.filter(DoctorProfile.status == state)
    total = query.count()
    rows = query.order_by(DoctorProfile.submitted_at, DoctorProfile.id).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    waiting = db.query(DoctorProfile)
    return {
        "items": [
            {"user_id": p.user_id, "full_name": p.full_name, "specialization": p.specialization,
             "status": p.status, "submitted_at": p.submitted_at}
            for p in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
        "waiting": waiting.filter(DoctorProfile.status == "pending").count(),
        "changes_waiting": waiting.filter(
            DoctorProfile.status == "approved", DoctorProfile.pending_changes.isnot(None)).count(),
    }


@router.get("/{user_id}")
def view_application(
    user_id: int, request: Request, admin: User = Depends(get_admin), db: Session = Depends(get_db)
):
    enforce([(f"admin-view:{admin.id}", 100, HOUR)])
    profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == user_id).first()
    # A draft was never sent to us, so admins cannot read it.
    if profile is None or profile.status == "draft":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    audit.record(db, "doctor.application_viewed", actor=admin, request=request, target_type="user", target_id=user_id)
    db.commit()
    return _out(db, profile, db.get(User, user_id))


@router.get("/{user_id}/documents/{kind}")
def view_document(
    user_id: int, kind: Literal["bmdc_certificate", "degree", "identity"], request: Request,
    admin: User = Depends(get_admin), db: Session = Depends(get_db),
):
    enforce([(f"admin-document:{admin.id}", 100, HOUR)])
    row = (
        db.query(DoctorDocument).join(DoctorProfile, DoctorProfile.user_id == DoctorDocument.user_id)
        .filter(DoctorDocument.user_id == user_id, DoctorDocument.kind == kind, DoctorProfile.status != "draft")
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    try:
        data = decrypt(row)
    except DocumentUnreadable as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="This document cannot be opened. Check DOCUMENT_ENCRYPTION_KEY on the server.",
        ) from exc
    audit.record(db, "doctor.document_viewed", actor=admin, request=request, target_type="user",
                 target_id=user_id, document=kind)
    db.commit()
    return Response(data, media_type="image/jpeg", headers={
        "Content-Disposition": "inline", "Content-Security-Policy": "default-src 'none'; sandbox",
    })


@router.post("/{user_id}/approve")
def approve(
    user_id: int, payload: Approval, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    profile, user = _open(db, user_id, admin, payload.version)
    if profile.status != "pending":
        raise _conflict("There is no application waiting for review.")
    if user.role != "patient" or user.suspended_at or not user.email_verified:
        raise _conflict("Only an active, ordinary account with a confirmed email can be approved.")
    if db.query(DoctorDocument).filter(DoctorDocument.user_id == user_id).count() != len(KINDS):
        raise _conflict("A required document is missing. Reject the application and ask for it.")
    profile.status, user.role = "approved", "doctor"
    user.token_version = User.token_version + 1  # they sign in again as a doctor
    _decided(profile, admin)
    audit.record(db, "doctor.approved", actor=admin, request=request, target_type="user", target_id=user_id,
                 version=profile.version, checked=["bmdc", "identity", "qualifications"])
    notify(db, user_id, "doctor_approved")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict(BMDC_TAKEN) from exc
    _tell(background, user)
    return _out(db, profile, user)


@router.post("/{user_id}/reject")
def reject(
    user_id: int, payload: Decision, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    profile, user = _open(db, user_id, admin, payload.version)
    if profile.status != "pending":
        raise _conflict("There is no application waiting for review.")
    profile.status = "rejected"
    _decided(profile, admin, payload.reason)
    audit.record(db, "doctor.rejected", actor=admin, request=request, target_type="user", target_id=user_id,
                 version=profile.version)
    notify(db, user_id, "doctor_rejected")
    db.commit()
    _tell(background, user)
    return _out(db, profile, user)


@router.post("/{user_id}/revoke")
def revoke(
    user_id: int, payload: Decision, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    """Ends doctor access at once. The account goes back to being a patient."""
    profile, user = _open(db, user_id, admin, payload.version)
    if profile.status != "approved":
        raise _conflict("This account is not a verified doctor.")
    profile.status, profile.pending_changes = "revoked", None
    if user.role == "doctor":
        user.role = "patient"
    user.token_version = User.token_version + 1
    _decided(profile, admin, payload.reason)
    stop_public(profile)
    jobs = cancel_future(db, user_id, "admin", as_doctor_only=True)
    audit.record(db, "doctor.revoked", actor=admin, request=request, target_type="user", target_id=user_id,
                 version=profile.version)
    notify(db, user_id, "doctor_revoked")
    db.commit()
    _tell(background, user)
    send_later(background, *jobs)
    return _out(db, profile, user)


@router.post("/{user_id}/changes/approve")
def approve_changes(
    user_id: int, payload: ChangeApproval, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    profile, user = _open(db, user_id, admin, payload.version)
    if profile.status != "approved" or not profile.pending_changes:
        raise _conflict("There are no changes waiting for review.")
    changes = {k: v for k, v in profile.pending_changes.items() if k in REVIEWED_FIELDS}
    for field, value in changes.items():
        setattr(profile, field, value)
    profile.pending_changes, profile.version, profile.updated_at = None, profile.version + 1, utc_now()
    audit.record(db, "doctor.changes_approved", actor=admin, request=request, target_type="user",
                 target_id=user_id, fields=sorted(changes))
    notify(db, user_id, "doctor_changes_approved")
    jobs = place_changed(db, user_id) if "workplace" in changes else []
    db.commit()
    _tell(background, user)
    send_later(background, *jobs)
    return _out(db, profile, user)


@router.post("/{user_id}/changes/reject")
def reject_changes(
    user_id: int, payload: Decision, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    profile, user = _open(db, user_id, admin, payload.version)
    if profile.status != "approved" or not profile.pending_changes:
        raise _conflict("There are no changes waiting for review.")
    fields = sorted(profile.pending_changes)
    profile.pending_changes, profile.decision_reason = None, payload.reason
    profile.version, profile.updated_at = profile.version + 1, utc_now()
    audit.record(db, "doctor.changes_rejected", actor=admin, request=request, target_type="user",
                 target_id=user_id, fields=fields)
    notify(db, user_id, "doctor_changes_rejected")
    db.commit()
    _tell(background, user)
    return _out(db, profile, user)
