"""Admin API. Every route needs an active admin.

Admins manage accounts and listings. No route here returns chats, photos, profiles
(blood group, area, date of birth) or requests of an individual patient.
"""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from app import audit, data_service
from app.booking import cancel_future, send_later
from app.database import ReleasingRoute, get_db
from app.models import AuditLog, HiddenListing, SiteSetting, User
from app.rate_limit import HOUR, MINUTE, check_password_attempts, enforce, record_password_failure
from app.security import require_role, utc_now, verify_csrf_origin, verify_password

PAGE_SIZE = 20
get_admin = require_role("admin")


def changing_admin(request: Request, admin: User = Depends(get_admin)) -> User:
    verify_csrf_origin(request)
    enforce([(f"admin-write:{admin.id}", 60, MINUTE)])
    return admin


router = APIRouter(prefix="/api/admin", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


class Reason(BaseModel):
    reason: str = Field(..., max_length=500)

    @field_validator("reason")
    @classmethod
    def has_reason(cls, v: str) -> str:
        if len(v.strip()) < 5:
            raise ValueError("Please write a short reason.")
        return v.strip()


class RoleChange(BaseModel):
    role: Literal["patient", "admin"]
    password: str = Field(..., min_length=1, max_length=128)


class ListingsSwitch(BaseModel):
    visible: bool


def _pages(total: int) -> int:
    return max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)


def _mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:2]}***@{domain}"


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# --- Overview: counts only, never a person. ---
_COUNTS = """
SELECT (SELECT count(*) FROM users) AS accounts,
       (SELECT count(*) FROM users WHERE role = 'admin') AS admins,
       (SELECT count(*) FROM users WHERE email_verified_at IS NOT NULL) AS confirmed_emails,
       (SELECT count(*) FROM users WHERE suspended_at IS NOT NULL) AS suspended,
       (SELECT count(DISTINCT patient_id) FROM chat_history
         WHERE created_at > LOCALTIMESTAMP - interval '7 days') AS chat_users_7d,
       (SELECT count(*) FROM doctor_profiles WHERE status = 'pending') AS doctors_waiting,
       (SELECT count(*) FROM doctor_profiles WHERE status = 'approved') AS doctors_verified,
       (SELECT count(*) FROM appointments WHERE status = 'confirmed' AND starts_at > now()) AS visits_coming,
       (SELECT count(*) FROM donor_requests WHERE status = 'open') AS blood_open,
       (SELECT count(*) FROM user_reports WHERE status = 'open') AS reports_open,
       (SELECT count(*) FROM audit_logs WHERE action = 'account.deleted'
         AND created_at > (now() AT TIME ZONE 'UTC') - interval '30 days') AS deleted_30d
"""
# created_at holds the database session's local time; days are counted in Bangladesh time.
_DAILY = """
WITH days AS (
  SELECT generate_series(0, 29) AS back, (now() AT TIME ZONE 'Asia/Dhaka')::date AS today
), joined AS (
  SELECT (created_at::timestamptz AT TIME ZONE 'Asia/Dhaka')::date AS day, count(*) AS n
  FROM users WHERE created_at > LOCALTIMESTAMP - interval '31 days' GROUP BY 1
), questions AS (
  SELECT (created_at::timestamptz AT TIME ZONE 'Asia/Dhaka')::date AS day, count(*) AS n
  FROM chat_history WHERE sender = 'user' AND created_at > LOCALTIMESTAMP - interval '31 days' GROUP BY 1
)
SELECT (today - back) AS day, coalesce(joined.n, 0) AS new_accounts, coalesce(questions.n, 0) AS chat_questions
FROM days LEFT JOIN joined ON joined.day = today - back LEFT JOIN questions ON questions.day = today - back
ORDER BY 1
"""


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    return {
        "counts": dict(db.execute(text(_COUNTS)).mappings().one()),
        "daily": [dict(row) for row in db.execute(text(_DAILY)).mappings()],
        "listings": data_service.listing_counts(),
    }


# --- Accounts ---
@router.get("/users")
def list_users(
    q: str = Query("", max_length=100),
    role: Literal["", "patient", "doctor", "admin"] = "",
    state: Literal["", "active", "suspended"] = "",
    page: int = Query(1, ge=1, le=100_000),
    admin: User = Depends(get_admin),
    db: Session = Depends(get_db),
):
    enforce([(f"admin-search:{admin.id}", 60, MINUTE)])
    query = db.query(User)
    if q.strip():
        term = _like(q.strip())
        query = query.filter(or_(User.full_name.ilike(term, escape="\\"), User.email.ilike(term, escape="\\")))
    if role:
        query = query.filter(User.role == role)
    if state:
        query = query.filter(User.suspended_at.isnot(None) if state == "suspended" else User.suspended_at.is_(None))
    total = query.count()
    rows = query.order_by(User.id.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    return {
        "items": [
            {
                "id": u.id, "full_name": u.full_name, "email": _mask(u.email), "role": u.role,
                "email_verified": u.email_verified, "suspended": u.suspended_at is not None,
                "created_at": u.created_at,
            }
            for u in rows
        ],
        "total": total, "page": page, "total_pages": _pages(total),
    }


def _target(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).with_for_update(key_share=True).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    return user


def _other_account(db: Session, user_id: int, admin: User) -> User:
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot do this to your own account. Ask another admin.",
        )
    return _target(db, user_id)


def _detail(user: User) -> dict:
    return {
        "id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role,
        "email_verified": user.email_verified, "created_at": user.created_at,
        "suspended": user.suspended_at is not None, "suspended_reason": user.suspended_reason,
    }


@router.get("/users/{user_id}")
def view_user(
    user_id: int, request: Request, admin: User = Depends(get_admin), db: Session = Depends(get_db)
):
    """The full email address is shown only here, and every look is logged."""
    enforce([(f"admin-view:{admin.id}", 100, HOUR)])
    user = _target(db, user_id)
    audit.record(db, "user.viewed", actor=admin, request=request, target_type="user", target_id=user.id)
    db.commit()
    return _detail(user)


@router.post("/users/{user_id}/suspend")
def suspend_user(
    user_id: int, payload: Reason, request: Request, background: BackgroundTasks,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    """Coming appointments and blood requests end, so nobody waits for something that will not happen."""
    from app.blood import leave as leave_blood  # that module needs this one first

    user = _other_account(db, user_id, admin)
    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Remove the admin role first, then suspend the account.",
        )
    if user.suspended_at is None:
        user.suspended_at, user.suspended_reason = utc_now(), payload.reason
        user.token_version = User.token_version + 1
        # The reason is free text, so it stays on the account and out of the permanent log.
        audit.record(db, "user.suspended", actor=admin, request=request, target_type="user", target_id=user.id)
        jobs = cancel_future(db, user_id, "admin") + leave_blood(db, user_id)
        db.commit()
        send_later(background, *jobs)
    return _detail(user)


@router.post("/users/{user_id}/reactivate")
def reactivate_user(
    user_id: int, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    user = _other_account(db, user_id, admin)
    if user.suspended_at is not None:
        user.suspended_at = user.suspended_reason = None
        audit.record(db, "user.reactivated", actor=admin, request=request, target_type="user", target_id=user.id)
        db.commit()
    return _detail(user)


@router.post("/users/{user_id}/end-sessions")
def end_sessions(
    user_id: int, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    user = _other_account(db, user_id, admin)
    user.token_version = User.token_version + 1
    audit.record(db, "user.sessions_ended", actor=admin, request=request, target_type="user", target_id=user.id)
    db.commit()
    return _detail(user)


@router.post("/users/{user_id}/role")
def change_role(
    user_id: int, payload: RoleChange, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    """Patient or admin only. The doctor role will come from verification, never from this switch."""
    check_password_attempts(request, admin.email)
    if not verify_password(payload.password, admin.password_hash):
        record_password_failure(request, admin.email)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="That password is not correct.")
    # One role change at a time, so two admins cannot remove each other at the same moment.
    db.execute(text("SELECT pg_advisory_xact_lock(7203)"))
    db.refresh(admin)
    if admin.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this page.")
    user = _other_account(db, user_id, admin)
    if user.role == "doctor":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A doctor account's role cannot be changed here."
        )
    if payload.role == "admin" and (user.suspended_at or not user.email_verified):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only an active account with a confirmed email can become an admin.",
        )
    if user.role != payload.role:
        before, user.role = user.role, payload.role
        user.token_version = User.token_version + 1
        audit.record(
            db, "user.role_changed", actor=admin, request=request,
            target_type="user", target_id=user.id, before=before, after=payload.role,
        )
        db.commit()
    return _detail(user)


# --- Doctor directory ---
@router.get("/listings")
def listings(
    q: str = Query("", max_length=100),
    state: Literal["", "shown", "hidden"] = "",
    page: int = Query(1, ge=1, le=10_000),
    db: Session = Depends(get_db),
):
    reasons = {row.external_key: row.reason for row in db.query(HiddenListing)}
    term = q.strip().lower()
    rows = [
        {
            "external_key": d["external_key"], "name": d["name"], "specialization": d["specialization"],
            "hospital": d["hospital"], "source_url": d["source_url"],
            "hidden": d["external_key"] in reasons, "reason": reasons.get(d["external_key"]),
        }
        for d in data_service.all_doctors()
        if not term or any(term in (d.get(k) or "").lower() for k in ("name", "hospital", "chamber", "specialization"))
    ]
    if state:
        rows = [r for r in rows if r["hidden"] == (state == "hidden")]
    start = (page - 1) * PAGE_SIZE
    return {
        "items": rows[start:start + PAGE_SIZE], "total": len(rows), "page": page,
        "total_pages": _pages(len(rows)), "summary": data_service.listing_counts(),
    }


@router.put("/listings/visibility")
def switch_listings(
    payload: ListingsSwitch, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    db.merge(SiteSetting(key=data_service.LISTINGS_SETTING, value=payload.visible, updated_at=utc_now()))
    audit.record(db, "listings.shown" if payload.visible else "listings.hidden", actor=admin, request=request,
                 target_type="directory", target_id="doctors")
    db.commit()
    data_service.refresh_visibility(db)
    return data_service.listing_counts()


def _known_listing(key: str) -> None:
    if not any(d["external_key"] == key for d in data_service.all_doctors()):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")


@router.post("/listings/{external_key}/hide")
def hide_listing(
    external_key: str, payload: Reason, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    _known_listing(external_key)
    db.merge(HiddenListing(external_key=external_key, reason=payload.reason, hidden_at=utc_now()))
    audit.record(db, "listing.hidden", actor=admin, request=request, target_type="listing", target_id=external_key)
    db.commit()
    data_service.refresh_visibility(db)
    return data_service.listing_counts()


@router.post("/listings/{external_key}/restore")
def restore_listing(
    external_key: str, request: Request,
    admin: User = Depends(changing_admin), db: Session = Depends(get_db),
):
    if db.query(HiddenListing).filter(HiddenListing.external_key == external_key).delete():
        audit.record(db, "listing.restored", actor=admin, request=request, target_type="listing", target_id=external_key)
        db.commit()
        data_service.refresh_visibility(db)
    return data_service.listing_counts()


# --- Audit log: read only. No route changes or deletes an entry, and the database refuses to. ---
@router.get("/audit")
def audit_log(
    action: str = Query("", max_length=60),
    actor_id: int | None = Query(None, ge=1),
    target_id: str = Query("", max_length=100),
    before: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if actor_id:
        query = query.filter(AuditLog.actor_id == actor_id)
    if target_id:
        query = query.filter(AuditLog.target_id == target_id)
    if before:
        query = query.filter(AuditLog.id < before)
    rows = query.order_by(AuditLog.id.desc()).limit(PAGE_SIZE + 1).all()
    return {
        "items": [
            {
                "id": r.id, "created_at": r.created_at, "actor_id": r.actor_id, "actor_role": r.actor_role,
                "action": r.action, "target_type": r.target_type, "target_id": r.target_id,
                "details": r.details, "ip": r.ip,
            }
            for r in rows[:PAGE_SIZE]
        ],
        "next_before": rows[PAGE_SIZE - 1].id if len(rows) > PAGE_SIZE else None,
        "actions": sorted(a for (a,) in db.query(AuditLog.action).distinct()),
    }
