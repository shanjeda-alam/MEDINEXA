"""Paying for an appointment through SSLCOMMERZ, or as a clearly marked simulation.

The browser is never believed. A payment is 'paid' only after this server asked the gateway's own
validation address about it and the reference, amount and currency all match. The database refuses
a real 'paid' without the gateway's validation number (008_phase_7.sql).

Modes: off, demo (no gateway, no money), sandbox (the gateway's test system), live.
Gateway documentation: https://developer.sslcommerz.com/doc/v4/
"""

import hashlib
import hmac
import logging
import re
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.admin import PAGE_SIZE, _pages, changing_admin, get_admin
from app.booking import email_job, notify, now, send_later
from app.config import settings
from app.database import ReleasingRoute, SessionLocal, get_db, release
from app.doctor import changing_doctor, changing_user, locked_profile
from app.models import Appointment, Payment, SiteSetting, User
from app.rate_limit import DAY, HOUR, MINUTE, check_password_attempts, client_ip, enforce, record_password_failure
from app.security import get_current_user, utc_now, verify_password

logger = logging.getLogger("medinexa.payments")
# This library writes whole addresses to its log, and the gateway wants our store password in the address.
logging.getLogger("httpx").setLevel(logging.WARNING)

SETTING = "payments_open"
HOSTS = {"sandbox": "https://sandbox.sslcommerz.com", "live": "https://securepay.sslcommerz.com"}
TAKEN = ("paid", "review", "refund_pending")  # money has arrived and was not given back
UNPAID = ("pending", "failed", "cancelled")

CLOSED = "Online payment is not open right now. You can pay at the clinic."
GATEWAY_DOWN = "The payment service does not answer right now. No money was taken. Please try again later."

router = APIRouter(prefix="/api/payments", route_class=ReleasingRoute)
doctor_router = APIRouter(prefix="/api/doctor", route_class=ReleasingRoute)
admin_router = APIRouter(prefix="/api/admin/payments", route_class=ReleasingRoute, dependencies=[Depends(get_admin)])


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _missing(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def is_open(db: Session) -> bool:
    if settings.PAYMENT_MODE == "off":
        return False
    setting = db.get(SiteSetting, SETTING, populate_existing=True)
    return setting is not None and setting.value is True


def shown_mode(db: Session) -> str:
    """For the website: off, demo, sandbox or live."""
    return settings.PAYMENT_MODE if is_open(db) else "off"


# --- The gateway ---
class GatewayError(Exception):
    pass


def _ask_gateway(method: str, path: str, values: dict, mode: str) -> dict:
    """One request. The answer is only data: every caller checks it. Errors never carry our password."""
    from app.hospital_service import _get_ssl_verify

    values = values | {"store_id": settings.SSLCOMMERZ_STORE_ID, "store_passwd": settings.SSLCOMMERZ_STORE_PASSWORD}
    try:
        with httpx.Client(verify=_get_ssl_verify(), timeout=httpx.Timeout(20.0, connect=8.0)) as client:
            sent = {"data": values} if method == "POST" else {"params": values | {"format": "json"}}
            response = client.request(method, HOSTS[mode] + path, **sent)
        answer = response.json() if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError) as exc:
        logger.error("Payment gateway: %s", type(exc).__name__)
        raise GatewayError from None
    if not isinstance(answer, dict):
        logger.error("Payment gateway: HTTP %s", response.status_code)
        raise GatewayError
    return answer


def signature_is_right(form: dict[str, str]) -> bool:
    """The gateway's own rule: MD5 over the named fields and the MD5 of our password, in order of name."""
    names = [n for n in form.get("verify_key", "").split(",") if n]
    # A signature that leaves out what matters proves nothing.
    if not {"tran_id", "status"} <= set(names) or (form.get("val_id") and "val_id" not in names):
        return False
    fields = {n: form[n] for n in names if n in form}
    fields["store_passwd"] = hashlib.md5(settings.SSLCOMMERZ_STORE_PASSWORD.encode()).hexdigest()
    joined = "&".join(f"{k}={fields[k]}" for k in sorted(fields))
    return hmac.compare_digest(hashlib.md5(joined.encode()).hexdigest(), form.get("verify_sign", ""))


def _money(value: object) -> Decimal | None:
    try:
        amount = Decimal(str(value))
        return amount if amount.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _taken(proof: dict) -> bool:
    return proof.get("status") in ("VALID", "VALIDATED") and bool(proof.get("val_id"))


def _matches(row: Payment, proof: dict) -> bool:
    """Our price, in taka."""
    currency = proof.get("currency_type") or proof.get("currency")
    return currency == row.currency and _money(proof.get("amount")) == row.amount


def _find_payment(row: Payment) -> dict | None:
    """Asks the gateway what happened to our reference. None: nothing was paid."""
    answer = _ask_gateway("GET", "/validator/api/merchantTransIDvalidationAPI.php", {"tran_id": row.reference}, row.mode)
    if answer.get("APIConnect") != "DONE":
        raise GatewayError
    found = answer.get("element")
    for item in found if isinstance(found, list) else []:
        if isinstance(item, dict) and item.get("tran_id") == row.reference and _taken(item):
            return _validate(str(item["val_id"]), row.reference, row.mode)
    return None


def _validate(val_id: str, reference: str, mode: str) -> dict | None:
    """The only source of a real 'paid'."""
    answer = _ask_gateway("GET", "/validator/api/validationserverAPI.php", {"val_id": val_id, "v": "1"}, mode)
    if answer.get("tran_id") != reference or answer.get("val_id") != val_id or not _taken(answer):
        return None
    return answer


# --- Changing a payment ---
def _locked(db: Session, payment_id: UUID, **owner) -> Payment:
    row = db.query(Payment).filter_by(id=payment_id, **owner).populate_existing().with_for_update().first()
    if row is None:
        raise _missing("Payment not found.")
    return row


def _tell(db: Session, row: Payment, what: str) -> list:
    """Notifications, and emails that name no amount and no doctor. The caller commits, then sends."""
    patient, doctor = (db.get(User, i) if i else None for i in (row.patient_id, row.doctor_id))
    if patient:
        if what == "demo":
            notify(db, patient.id, "payment_demo_done")
        elif what == "paid":
            notify(db, patient.id, "payment_received")
        elif what == "review":
            notify(db, patient.id, "payment_review")
        elif what == "refunded":
            notify(db, patient.id, "payment_refunded")
    if doctor and what == "paid":
        notify(db, doctor.id, "payment_for_doctor")
    return [email_job(patient, "account_news")] if what != "demo" else []


def settle(db: Session, payment_id: UUID, proof: dict) -> list:
    """Records money that the gateway confirmed. Safe to repeat: the same message changes nothing twice."""
    visit = db.query(Payment.appointment_id).filter(Payment.id == payment_id).scalar()
    # Two payments of one visit take turns, so only one can become 'paid'.
    if visit:
        db.execute(text("SELECT pg_advisory_xact_lock(7208, :id)"), {"id": visit})
    row = _locked(db, payment_id)
    if row.mode == "demo" or row.status not in UNPAID:
        return []
    row.gateway_validation_id = str(proof["val_id"])[:60]
    row.gateway_transaction_id = str(proof.get("bank_tran_id") or "")[:100] or None
    row.method = re.sub(r"[^\w .\-]", "", str(proof.get("card_type") or ""))[:60] or None
    row.paid_at = row.checked_at = row.updated_at = now()
    paid_already = row.appointment_id and db.query(Payment.id).filter(
        Payment.appointment_id == row.appointment_id, Payment.mode == row.mode, Payment.id != row.id,
        Payment.status.in_(TAKEN)).first()
    if not _matches(row, proof):
        row.status, row.review_reason = "review", "mismatch"
    elif paid_already:
        row.status, row.review_reason = "review", "duplicate"
    elif str(proof.get("risk_level")) != "0":  # the gateway asks shops to hold these
        row.status, row.review_reason = "review", "risk"
    else:
        row.status = "paid"
    audit.record(db, "payment.paid" if row.status == "paid" else "payment.needs_review", actor_role="system",
                 target_type="payment", target_id=row.reference, mode=row.mode)
    try:
        db.flush()
    except IntegrityError:  # this validation number already belongs to another payment
        db.rollback()
        logger.error("Payment validation number used twice")
        return []
    jobs = _tell(db, row, row.status)
    db.commit()
    return jobs


def _end(db: Session, payment_id: UUID, status_: Literal["failed", "cancelled"]) -> None:
    row = _locked(db, payment_id)
    if row.status == "pending":
        row.status, row.updated_at = status_, now()
        audit.record(db, "payment.failed" if status_ == "failed" else "payment.cancelled", actor_role="system",
                     target_type="payment", target_id=row.reference, mode=row.mode)
    db.commit()


def _refresh(db: Session, row: Payment, give_up: bool = False) -> list:
    """Asks the gateway about a payment that is still open. Holds no connection while waiting."""
    payment_id = row.id
    db.expunge(row)
    release(db)
    proof = _find_payment(row)
    if proof:
        return settle(db, payment_id, proof)
    if give_up:
        _end(db, payment_id, "cancelled")
    else:
        db.query(Payment).filter(Payment.id == payment_id).update(
            {Payment.checked_at: now()}, synchronize_session=False)
        db.commit()
    return []


# --- What people see ---
def _needs_refund(row: Payment, visit: Appointment | None) -> bool:
    if row.status != "paid":
        return False
    return visit is None or visit.status in ("declined", "cancelled") or (
        visit.status == "requested" and visit.starts_at <= now())


def _for_patient(row: Payment, visit: Appointment | None) -> dict:
    return {
        "id": row.id, "reference": row.reference, "mode": row.mode, "amount": float(row.amount), "status": row.status,
        "visit_number": row.visit_number, "visit_at": visit.starts_at if visit else None,
        "doctor_name": visit.doctor_name if visit else None, "method": row.method,
        "transaction": row.gateway_transaction_id, "created_at": row.created_at, "paid_at": row.paid_at,
        "refunded_at": row.refunded_at, "needs_refund": _needs_refund(row, visit),
    }


def can_pay(visit: Appointment, state: str | None) -> bool:
    return bool(visit.fee and visit.status == "confirmed" and visit.ends_at > now() and state not in TAKEN)


def of_visits(db: Session, visits: list[Appointment]) -> dict[int, dict]:
    """The state of payment for each visit: a simulation is never mixed with real money."""
    if not visits:
        return {}
    order = {s: n for n, s in enumerate(("paid", "review", "refund_pending", "refunded", "pending", "failed", "cancelled"))}
    rows = db.query(Payment).filter(Payment.appointment_id.in_([v.id for v in visits]))
    demo = settings.PAYMENT_MODE == "demo"
    rows = rows.filter(Payment.mode == "demo" if demo else Payment.mode != "demo")
    found: dict[int, Payment] = {}
    for row in rows:
        best = found.get(row.appointment_id)
        if best is None or order[row.status] < order[best.status]:
            found[row.appointment_id] = row
    return {k: {"status": p.status, "mode": p.mode} for k, p in found.items()}


def reading(user: User = Depends(get_current_user)) -> User:
    enforce([(f"payment-read:{user.id}", 60, MINUTE)])
    return user


@router.get("")
def my_payments(user: User = Depends(reading), db: Session = Depends(get_db)):
    rows = (
        db.query(Payment, Appointment).outerjoin(Appointment, Appointment.id == Payment.appointment_id)
        .filter(Payment.patient_id == user.id).order_by(Payment.created_at.desc()).limit(100).all()
    )
    return {"mode": shown_mode(db), "items": [_for_patient(p, a) for p, a in rows]}


def export_data(db: Session, user_id: int) -> dict:
    rows = (
        db.query(Payment, Appointment).outerjoin(Appointment, Appointment.id == Payment.appointment_id)
        .filter(Payment.patient_id == user_id).order_by(Payment.created_at)
    )
    return {"payments": [{k: v for k, v in _for_patient(p, a).items() if k != "id"} for p, a in rows]}


# --- Paying ---
class Start(BaseModel):
    appointment_id: int
    phone: str | None = Field(default=None, max_length=30)
    consent: Literal[True]


def _open_gateway(row: Payment, user: User, phone: str) -> str:
    """The address of the gateway's own page. Card and wallet details are typed there, never here."""
    back = f"{settings.PUBLIC_API_URL}/api/payments/gateway"
    answer = _ask_gateway("POST", "/gwprocess/v4/api.php", {
        "total_amount": f"{row.amount:.2f}", "currency": "BDT", "tran_id": row.reference,
        "success_url": f"{back}/return", "fail_url": f"{back}/return", "cancel_url": f"{back}/return", "ipn_url": f"{back}/ipn",
        # Nothing about the doctor, the specialty or the reason of the visit.
        "product_name": "Appointment", "product_category": "Service", "product_profile": "non-physical-goods",
        "shipping_method": "NO", "num_of_item": "1",
        "cus_name": user.full_name[:50], "cus_email": user.email[:50], "cus_phone": phone[:20],
        "cus_add1": "Bangladesh", "cus_city": "Dhaka", "cus_postcode": "1000", "cus_country": "Bangladesh",
    }, row.mode)
    page = str(answer.get("GatewayPageURL") or "")
    address = urlsplit(page)
    host = address.hostname or ""
    if answer.get("status") != "SUCCESS" or address.scheme != "https" or not (
            host == "sslcommerz.com" or host.endswith(".sslcommerz.com")):
        logger.error("Payment gateway refused to start a payment")
        raise GatewayError
    return page


@router.post("", status_code=status.HTTP_201_CREATED)
def start(payload: Start, background: BackgroundTasks, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    from app.doctor import ContactDetails

    enforce([(f"pay:{user.id}", 10, HOUR), (f"pay-day:{user.id}", 30, DAY)])
    if not is_open(db):
        raise _conflict(CLOSED)
    if not user.email_verified:
        raise _conflict("Please confirm your email address first.")
    mode = settings.PAYMENT_MODE
    visit = db.query(Appointment).filter_by(id=payload.appointment_id, patient_id=user.id).first()
    if visit is None:
        raise _missing("Appointment not found.")
    phone = payload.phone or visit.contact_phone or ""
    if mode != "demo":
        try:
            phone = ContactDetails.bangladesh_mobile(phone)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    waiting = db.query(Payment).filter_by(appointment_id=visit.id, mode=mode, status="pending").first()
    if waiting and mode != "demo":
        # An earlier attempt may have been paid a moment ago. The gateway knows.
        try:
            send_later(background, *_refresh(db, waiting, give_up=True))
        except GatewayError as exc:
            raise HTTPException(status_code=503, detail=GATEWAY_DOWN) from exc
    db.execute(text("SELECT pg_advisory_xact_lock(7208, :id)"), {"id": payload.appointment_id})
    visit = db.query(Appointment).filter_by(id=payload.appointment_id, patient_id=user.id).populate_existing().first()
    if visit is None:
        raise _missing("Appointment not found.")
    if db.query(Payment.id).filter(Payment.appointment_id == visit.id, Payment.mode == mode, Payment.status.in_(TAKEN)).first():
        raise _conflict("This appointment is already paid.")
    if not can_pay(visit, None):
        raise _conflict("You can pay online after the doctor accepts the appointment, until it ends, if the doctor set a fee.")
    row = db.query(Payment).filter_by(appointment_id=visit.id, mode=mode, status="pending").first()
    if row is None:
        row = Payment(
            reference=f"MDX{'D' if mode == 'demo' else ''}{secrets.token_hex(10).upper()}", mode=mode, patient_id=user.id,
            doctor_id=visit.doctor_id, appointment_id=visit.id, visit_number=visit.id, amount=Decimal(visit.fee))
        db.add(row)
        db.flush()
        audit.record(db, "payment.started", actor=user, target_type="payment", target_id=row.reference, mode=mode)
    db.commit()
    db.refresh(row)
    if mode == "demo":
        return {"payment": _for_patient(row, visit), "gateway_url": None}
    answer = _for_patient(row, visit)
    db.expunge(row)
    release(db)
    try:
        return {"payment": answer, "gateway_url": _open_gateway(row, user, phone)}
    except GatewayError as exc:
        _end(db, row.id, "failed")
        raise HTTPException(status_code=503, detail=GATEWAY_DOWN) from exc


class DemoResult(BaseModel):
    result: Literal["paid", "failed", "cancelled"]


@router.post("/{payment_id}/demo")
def finish_demo(payment_id: UUID, payload: DemoResult, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """Ends a simulated payment. Works only on rows that were made as a demo, while the site is in demo mode."""
    if settings.PAYMENT_MODE != "demo" or not is_open(db):
        raise _conflict(CLOSED)
    row = _locked(db, payment_id, patient_id=user.id)
    if row.mode != "demo" or row.status != "pending":
        raise _conflict("This payment has already ended.")
    visit = db.get(Appointment, row.appointment_id) if row.appointment_id else None
    if payload.result == "paid" and (visit is None or not can_pay(visit, None)):
        raise _conflict("This appointment can no longer be paid.")
    row.status, row.updated_at = payload.result, now()
    if payload.result == "paid":
        row.paid_at, row.method = now(), "DEMO"
        _tell(db, row, "demo")
    audit.record(db, {"paid": "payment.demo_finished", "failed": "payment.failed", "cancelled": "payment.cancelled"}[payload.result],
                 actor=user, target_type="payment", target_id=row.reference, mode="demo")
    db.commit()
    return _for_patient(row, visit)


@router.post("/{payment_id}/check")
def check_again(payment_id: UUID, background: BackgroundTasks, user: User = Depends(changing_user), db: Session = Depends(get_db)):
    """For a patient who came back before the gateway's message did."""
    enforce([(f"pay-check:{user.id}", 20, HOUR)])
    row = db.query(Payment).filter_by(id=payment_id, patient_id=user.id).first()
    if row is None:
        raise _missing("Payment not found.")
    if row.mode == settings.PAYMENT_MODE and row.mode != "demo" and row.status in UNPAID:
        try:
            send_later(background, *_refresh(db, row))
        except GatewayError as exc:
            raise HTTPException(status_code=503, detail="The payment service does not answer right now. Please try again later.") from exc
    row = db.query(Payment).filter_by(id=payment_id, patient_id=user.id).populate_existing().first()
    if row is None:
        raise _missing("Payment not found.")
    return _for_patient(row, db.get(Appointment, row.appointment_id) if row.appointment_id else None)


# --- Messages from the gateway. No session: each one must carry the right signature. ---
def _heard(form: dict[str, str]) -> tuple[str, list]:
    """Returns our reference if the message is genuine, and emails to send."""
    reference = form.get("tran_id", "")
    if not settings.payment_gateway or not re.fullmatch(r"MDX[0-9A-F]{20}", reference) or not signature_is_right(form):
        return "", []
    with SessionLocal() as db:
        row = db.query(Payment).filter_by(reference=reference, mode=settings.PAYMENT_MODE).first()
        if row is None:
            return "", []
        if row.status not in UNPAID:
            return reference, []
        payment_id = row.id
        db.commit()  # gives the connection back while the gateway is asked
        said = form.get("status")
        if said in ("VALID", "VALIDATED") and form.get("val_id"):
            proof = _validate(form["val_id"][:60], reference, settings.PAYMENT_MODE)
            return reference, settle(db, payment_id, proof) if proof else []
        if said in ("FAILED", "CANCELLED", "UNATTEMPTED", "EXPIRED"):
            _end(db, payment_id, "cancelled" if said in ("CANCELLED", "UNATTEMPTED", "EXPIRED") else "failed")
        return reference, []


async def _form(request: Request) -> dict[str, str]:
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > 20_000:
            raise HTTPException(status_code=413, detail="Request failed. Please try again.")
    try:
        return dict(parse_qsl(body.decode("utf-8"), keep_blank_values=True, max_num_fields=100))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Request failed. Please try again.") from exc


@router.post("/gateway/ipn", include_in_schema=True)
async def gateway_message(request: Request, background: BackgroundTasks):
    """The gateway's server tells us that something happened. We then ask it back."""
    enforce([(f"ipn:{client_ip(request)}", 120, MINUTE)])
    form = await _form(request)
    try:
        reference, jobs = await run_in_threadpool(_heard, form)
    except GatewayError as exc:  # an error status makes the gateway, or our own check, try again
        raise HTTPException(status_code=503, detail=GATEWAY_DOWN) from exc
    if not reference:
        raise HTTPException(status_code=400, detail="Request failed. Please try again.")
    send_later(background, *jobs)
    return {"received": True}


@router.post("/gateway/return")
async def gateway_return(request: Request, background: BackgroundTasks):
    """The patient's browser comes back from the gateway. It proves nothing, so the same checks run."""
    enforce([(f"pay-return:{client_ip(request)}", 60, MINUTE)])
    reference = ""
    try:
        reference, jobs = await run_in_threadpool(_heard, await _form(request))
        send_later(background, *jobs)
    except GatewayError:
        pass  # the page offers "Check again"
    page = f"{settings.FRONTEND_ORIGIN}/dashboard/payments"
    return RedirectResponse(f"{page}#{reference}" if reference else page, status_code=303)


# --- The doctor's price ---
class Fee(BaseModel):
    fee: int | None = Field(..., ge=10, le=50_000)


@doctor_router.put("/fee")
def set_fee(payload: Fee, doctor: User = Depends(changing_doctor), db: Session = Depends(get_db)):
    """For new bookings only. Visits already made keep the price that the patient saw."""
    profile = locked_profile(db, doctor.id)
    if profile.consultation_fee != payload.fee:
        profile.consultation_fee, profile.updated_at = payload.fee, utc_now()
        audit.record(db, "doctor.fee_changed", actor=doctor, target_type="user", target_id=doctor.id)
        db.commit()
    return {"fee": profile.consultation_fee}


# --- Oversight ---
def _for_admin(row: Payment, visit: Appointment | None) -> dict:
    """No patient name, email or phone number. The appointment number is enough to find the case."""
    return {
        "id": row.id, "reference": row.reference, "mode": row.mode, "amount": float(row.amount), "status": row.status,
        "review_reason": row.review_reason, "visit_number": row.visit_number,
        "visit_status": visit.status if visit else None, "method": row.method,
        "transaction": row.gateway_transaction_id, "created_at": row.created_at, "paid_at": row.paid_at,
        "refunded_at": row.refunded_at, "needs_refund": _needs_refund(row, visit),
    }


_WAITING = or_(Payment.status.in_(("review", "refund_pending")), and_(Payment.status == "paid", or_(
    Appointment.id.is_(None), Appointment.status.in_(("declined", "cancelled")),
    and_(Appointment.status == "requested", Appointment.starts_at <= func.now()))))


@admin_router.get("")
def admin_list(
    state: Literal["", "waiting", "pending", "paid", "failed", "cancelled", "review", "refund_pending", "refunded"] = "",
    page: int = Query(1, ge=1, le=10_000), db: Session = Depends(get_db),
):
    rows = db.query(Payment, Appointment).outerjoin(Appointment, Appointment.id == Payment.appointment_id)
    waiting = rows.filter(_WAITING)
    query = waiting if state == "waiting" else rows.filter(Payment.status == state) if state else rows
    total = query.count()
    sums = db.query(Payment.mode, func.count(), func.sum(Payment.amount)).filter(
        Payment.status == "paid").group_by(Payment.mode).all()
    return {
        "mode": settings.PAYMENT_MODE, "open": is_open(db), "waiting": waiting.count(),
        "paid": {mode: {"count": count, "amount": float(amount)} for mode, count, amount in sums},
        "items": [_for_admin(p, a) for p, a in query.order_by(Payment.created_at.desc(), Payment.reference)
                  .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)],
        "total": total, "page": page, "total_pages": _pages(total),
    }


class Switch(BaseModel):
    open: bool


@admin_router.put("/switch")
def switch(payload: Switch, request: Request, admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    if payload.open and settings.PAYMENT_MODE == "off":
        raise _conflict("Set PAYMENT_MODE on the server first. The deployment guide explains how.")
    db.merge(SiteSetting(key=SETTING, value=payload.open, updated_at=utc_now()))
    audit.record(db, "payment.opened" if payload.open else "payment.closed", actor=admin, request=request,
                 target_type="payments", target_id=None, mode=settings.PAYMENT_MODE)
    db.commit()
    return {"open": is_open(db)}


class Confirmed(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


def _admin_payment(db: Session, payment_id: UUID, admin: User, request: Request, password: str) -> Payment:
    """Money moves only after the admin types their password again, and never for their own account."""
    check_password_attempts(request, admin.email)
    if not verify_password(password, admin.password_hash):
        record_password_failure(request, admin.email)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="That password is not correct.")
    release(db)
    row = _locked(db, payment_id)
    if admin.id in (row.patient_id, row.doctor_id):
        raise _conflict("You cannot do this to your own account. Ask another admin.")
    return row


def _visit(db: Session, row: Payment) -> Appointment | None:
    return db.get(Appointment, row.appointment_id) if row.appointment_id else None


@admin_router.post("/{payment_id}/accept")
def accept(payment_id: UUID, payload: Confirmed, request: Request, background: BackgroundTasks,
           admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """After the admin checked a held payment in the gateway's own panel. Only for one that was held for risk."""
    row = _admin_payment(db, payment_id, admin, request, payload.password)
    if row.status != "review" or row.review_reason != "risk":
        raise _conflict("This payment cannot be accepted. Please refund it.")
    row.status, row.updated_at = "paid", now()
    audit.record(db, "payment.accepted", actor=admin, request=request, target_type="payment", target_id=row.reference, mode=row.mode)
    jobs = _tell(db, row, "paid")
    db.commit()
    send_later(background, *jobs)
    return _for_admin(row, _visit(db, row))


def _refund_done(db: Session, row: Payment, admin: User | None, request: Request | None) -> list:
    row.status, row.refunded_at, row.updated_at = "refunded", now(), now()
    audit.record(db, "payment.refunded", actor=admin, actor_role=None if admin else "system", request=request,
                 target_type="payment", target_id=row.reference, mode=row.mode)
    return _tell(db, row, "refunded") if row.mode != "demo" else []


@admin_router.post("/{payment_id}/refund")
def refund(payment_id: UUID, payload: Confirmed, request: Request, background: BackgroundTasks,
           admin: User = Depends(changing_admin), db: Session = Depends(get_db)):
    """Sends the whole amount back, or asks about a refund that was already sent."""
    row = _admin_payment(db, payment_id, admin, request, payload.password)
    if row.status not in TAKEN:
        raise _conflict("Only a paid payment can be refunded.")
    if row.mode == "demo":
        _refund_done(db, row, admin, request)
        db.commit()
        return _for_admin(row, _visit(db, row))
    if row.mode != settings.PAYMENT_MODE:
        raise _conflict("This payment belongs to another payment mode. Refund it in the gateway's own panel.")
    if not row.gateway_transaction_id:
        raise _conflict("The bank's transaction number is missing. Refund it in the gateway's own panel.")
    again = row.status == "refund_pending" and not row.gateway_refund_id  # sent before, and the answer never came
    if again and row.updated_at > now() - timedelta(minutes=2):
        raise _conflict("This refund was sent a moment ago. Please check it again in a few minutes.")
    if row.status != "refund_pending":  # written down first, so a lost answer is never sent twice as something new
        row.status, row.updated_at = "refund_pending", now()
        audit.record(db, "payment.refund_started", actor=admin, request=request, target_type="payment",
                     target_id=row.reference, mode=row.mode)
    else:
        row.updated_at = now()
    db.commit()
    db.refresh(row)
    facts = {"bank_tran_id": row.gateway_transaction_id, "refund_trans_id": f"{row.reference}R",
             "refund_amount": f"{row.amount:.2f}", "refund_remarks": "Appointment refund", "refe_id": row.reference}
    ask, mode = row.gateway_refund_id, row.mode
    db.expunge(row)
    release(db)
    try:
        answer = _ask_gateway("GET", "/validator/api/merchantTransIDvalidationAPI.php",
                              {"refund_ref_id": ask} if ask else facts, mode)
    except GatewayError as exc:
        raise HTTPException(status_code=503, detail="The payment service does not answer. The refund is not confirmed yet. Please check again later.") from exc
    row = _locked(db, payment_id)
    jobs = []
    said = str(answer.get("status") or "").lower()
    if row.status == "refund_pending" and answer.get("APIConnect") == "DONE":
        if answer.get("refund_ref_id"):
            row.gateway_refund_id = str(answer["refund_ref_id"])[:60]
        if ask and said == "refunded":
            jobs = _refund_done(db, row, admin, request)
        elif said in ("failed", "cancelled") and not again:  # a repeat is also refused when the first one worked
            row.status, row.gateway_refund_id = ("review" if row.review_reason else "paid"), None
            audit.record(db, "payment.refund_failed", actor=admin, request=request, target_type="payment",
                         target_id=row.reference, mode=row.mode)
        row.checked_at = row.updated_at = now()
    db.commit()
    send_later(background, *jobs)
    if said in ("failed", "cancelled"):
        raise _conflict("The gateway refused this refund. Please look in the gateway's own panel.")
    return _for_admin(row, _visit(db, row))


# --- Regular tidying ---
def tidy(db: Session) -> list:
    """Ends old attempts. A paid one whose message got lost is found by asking the gateway."""
    db.query(Payment).filter(
        Payment.mode == "demo", Payment.status == "pending", Payment.created_at < now() - timedelta(hours=1),
    ).update({Payment.status: "cancelled", Payment.updated_at: now()}, synchronize_session=False)
    db.commit()
    if not settings.payment_gateway:
        return []
    old = db.query(Payment).filter(
        Payment.mode == settings.PAYMENT_MODE, Payment.status == "pending", Payment.created_at < now() - timedelta(minutes=30),
        or_(Payment.checked_at.is_(None), Payment.checked_at < now() - timedelta(minutes=30)),
    ).order_by(Payment.created_at).limit(20).all()
    jobs = []
    for row in old:
        try:
            jobs += _refresh(db, row, give_up=row.created_at < now() - timedelta(hours=24))
        except GatewayError:
            break  # it does not answer: next time
    return jobs
