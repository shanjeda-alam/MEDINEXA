"""Payments: the browser is never believed, nothing is paid twice, demo and real money never mix, refunds."""

import hashlib
import threading
from urllib.parse import urlencode

import httpx
import psycopg
import pytest

from conftest import PASSWORD, TEST_URL
from test_admin import admin, log, sql  # noqa: F401
from test_appointments import act, book, clinic, confirmed, news, people, second  # noqa: F401
from test_doctors import applicant, doctor, make_applicant  # noqa: F401

from app import payments
from app.config import Settings, settings
from app.database import SessionLocal, engine
from app.rate_limit import limiter

STORE = "store-password-for-tests"


class Gateway:
    """Answers like the documented SSLCOMMERZ API."""

    def __init__(self):
        self.sessions, self.paid, self.calls, self.down, self.connections = {}, {}, [], False, []
        self.page = "https://sandbox.sslcommerz.com/gwprocess/v4/pay"
        self.refund_answers = []

    def __call__(self, method, path, values, mode):
        self.calls.append((method, path, values))
        self.connections.append(engine.pool.checkedout())
        if self.down:
            raise payments.GatewayError
        if path.endswith("api.php"):
            self.sessions[values["tran_id"]] = values
            return {"status": "SUCCESS", "sessionkey": "K", "GatewayPageURL": self.page}
        if path.endswith("validationserverAPI.php"):
            return next((p for p in self.paid.values() if p["val_id"] == values["val_id"]), {"status": "INVALID_TRANSACTION"})
        if "refund_trans_id" in values or "refund_ref_id" in values:
            return self.refund_answers.pop(0)
        found = self.paid.get(values["tran_id"])
        return {"APIConnect": "DONE", "no_of_trans_found": int(bool(found)), "element": [found] if found else []}

    def pay(self, reference, **changes):
        self.paid[reference] = dict(
            status="VALID", tran_id=reference, val_id=f"V{reference}", amount=self.sessions[reference]["total_amount"],
            currency="BDT", currency_type="BDT", bank_tran_id=f"B{reference}", card_type="BKASH-BKash", risk_level="0") | changes
        return self.paid[reference]


def signed(password=STORE, **fields):
    names = sorted(fields)
    joined = "&".join(f"{k}={v}" for k, v in sorted((fields | {"store_passwd": hashlib.md5(password.encode()).hexdigest()}).items()))
    return fields | {"verify_key": ",".join(names), "verify_sign": hashlib.md5(joined.encode()).hexdigest()}


def tell(client, form, where="ipn"):
    return client.post(f"/api/payments/gateway/{where}", content=urlencode(form),
                       headers={"Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False)


def message(reference, status="VALID", **more):
    return signed(tran_id=reference, status=status, val_id=f"V{reference}", amount="500.00", **more)


def open_payments(admin, mode):  # noqa: F811
    settings.PAYMENT_MODE = mode
    settings.SSLCOMMERZ_STORE_ID, settings.SSLCOMMERZ_STORE_PASSWORD = "store", STORE
    settings.PUBLIC_API_URL = "https://api.example.test"
    assert admin.put("/api/admin/payments/switch", json={"open": True}).status_code == 200


@pytest.fixture
def gateway(monkeypatch):
    fake = Gateway()
    monkeypatch.setattr(payments, "_ask_gateway", fake)
    return fake


@pytest.fixture
def visit(clinic, people):  # noqa: F811
    """A confirmed visit with a price."""
    assert clinic.put("/api/doctor/fee", json={"fee": 500}).status_code == 200
    patient = people()
    found = book(patient, clinic.id, fee=500)
    assert found.status_code == 201, found.text
    found = found.json()
    act(clinic, found, "accept", "doctor/")
    patient.visit = found["id"]
    return patient


def start(patient, **changes):
    return patient.post("/api/payments", json=dict(appointment_id=patient.visit, consent=True) | changes)


def mine(patient):
    return patient.get("/api/payments").json()["items"]


@pytest.fixture
def paying(admin, visit, gateway):  # noqa: F811
    open_payments(admin, "sandbox")
    r = start(visit)
    assert r.status_code == 201, r.text
    visit.reference, visit.payment = r.json()["payment"]["reference"], r.json()["payment"]["id"]
    return visit


# --- Closed by default ---
def test_off_until_the_server_and_an_admin_agree(admin, visit):  # noqa: F811
    assert start(visit).status_code == 409 and visit.get("/api/auth/options").json()["payments"] == "off"
    r = admin.put("/api/admin/payments/switch", json={"open": True})
    assert r.status_code == 409 and "PAYMENT_MODE" in r.json()["detail"]
    settings.PAYMENT_MODE = "demo"
    assert start(visit).status_code == 409
    open_payments(admin, "demo")
    assert visit.get("/api/auth/options").json()["payments"] == "demo" and start(visit).status_code == 201


@pytest.mark.parametrize("env", [
    dict(PAYMENT_MODE="maybe"), dict(PAYMENT_MODE="sandbox"),
    dict(PAYMENT_MODE="sandbox", SSLCOMMERZ_STORE_ID="a", SSLCOMMERZ_STORE_PASSWORD="b"),
    dict(PAYMENT_MODE="sandbox", SSLCOMMERZ_STORE_ID="a", SSLCOMMERZ_STORE_PASSWORD="b", PUBLIC_API_URL="http://x.test"),
    dict(PAYMENT_MODE="live", SSLCOMMERZ_STORE_ID="a", SSLCOMMERZ_STORE_PASSWORD="b", PUBLIC_API_URL="https://x.test"),
])
def test_unsafe_settings_stop_the_start(monkeypatch, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(RuntimeError, match="PAYMENT_MODE"):
        Settings()


# --- The price ---
def test_the_visit_keeps_the_price_that_the_patient_saw(clinic, visit, people):  # noqa: F811
    assert clinic.put("/api/doctor/fee", json={"fee": 900}).status_code == 200
    assert visit.get("/api/appointments").json()["upcoming"][0]["fee"] == 500
    other = people("other")
    assert "fee has changed" in book(other, clinic.id, fee=500).json()["detail"]
    assert "fee has changed" in book(other, clinic.id).json()["detail"]
    for wrong in (0, 9, 50_001, "x", 10.5, -5):
        assert clinic.put("/api/doctor/fee", json={"fee": wrong}).status_code == 422
    assert visit.put("/api/doctor/fee", json={"fee": 100}).status_code == 403
    assert clinic.put("/api/doctor/fee", json={"fee": None}).json() == {"fee": None}


# --- Demo ---
def test_demo_is_marked_everywhere_and_never_reaches_a_gateway(admin, clinic, visit, gateway):  # noqa: F811
    open_payments(admin, "demo")
    r = start(visit).json()
    assert r["gateway_url"] is None and r["payment"]["mode"] == "demo" and r["payment"]["reference"].startswith("MDXD")
    assert start(visit).json()["payment"]["id"] == r["payment"]["id"]  # a second press makes nothing new
    done = visit.post(f"/api/payments/{r['payment']['id']}/demo", json={"result": "paid"}).json()
    assert (done["status"], done["method"], done["transaction"]) == ("paid", "DEMO", None)
    assert gateway.calls == [] and news(visit)[0] == "payment_demo_done" and "payment_for_doctor" not in news(clinic)
    assert clinic.get("/api/doctor/appointments?view=upcoming").json()["items"][0]["payment"] == {"status": "paid", "mode": "demo"}
    assert visit.post(f"/api/payments/{r['payment']['id']}/demo", json={"result": "failed"}).status_code == 409
    assert start(visit).status_code == 409
    # With real money switched on, a demo counts for nothing.
    settings.PAYMENT_MODE = "sandbox"
    assert clinic.get("/api/doctor/appointments?view=upcoming").json()["items"][0]["payment"] is None
    assert visit.get("/api/appointments").json()["upcoming"][0]["can_pay"] is True
    assert start(visit).status_code == 201


@pytest.mark.parametrize("result", ["failed", "cancelled"])
def test_demo_can_fail_and_be_tried_again(admin, visit, result):  # noqa: F811
    open_payments(admin, "demo")
    first = start(visit).json()["payment"]["id"]
    assert visit.post(f"/api/payments/{first}/demo", json={"result": result}).json()["status"] == result
    assert visit.get("/api/appointments").json()["upcoming"][0]["can_pay"] is True
    assert start(visit).json()["payment"]["id"] != first


def test_demo_button_cannot_finish_a_real_payment(paying):
    assert paying.post(f"/api/payments/{paying.payment}/demo", json={"result": "paid"}).status_code == 409
    settings.PAYMENT_MODE = "demo"
    assert paying.post(f"/api/payments/{paying.payment}/demo", json={"result": "paid"}).status_code == 409
    assert mine(paying)[0]["status"] == "pending"


# --- Starting a real one ---
def test_the_gateway_gets_the_price_from_the_server_and_no_health_detail(paying, gateway):
    sent = gateway.sessions[paying.reference]
    assert sent["total_amount"] == "500.00" and sent["currency"] == "BDT" and len(sent["tran_id"]) <= 30
    assert sent["ipn_url"] == "https://api.example.test/api/payments/gateway/ipn"
    assert not any(w in str(sent) for w in ("Chest", "Cardiology", "Dr.", "Applicant"))
    assert set(gateway.connections) == {0}  # nobody else waits while the gateway thinks
    assert paying.get("/api/payments").text.count(STORE) == 0


def test_amount_cannot_be_chosen_by_the_browser(admin, visit, gateway):  # noqa: F811
    open_payments(admin, "sandbox")
    assert start(visit, amount=10, fee=10, total_amount="10").json()["payment"]["amount"] == 500


@pytest.mark.parametrize("page", ["https://evil.test/pay", "http://sandbox.sslcommerz.com/x", "https://sslcommerz.com.evil.test/", "javascript:alert(1)", ""])
def test_only_the_gateways_own_page_is_opened(admin, visit, gateway, page):  # noqa: F811
    open_payments(admin, "sandbox")
    gateway.page = page
    assert start(visit).status_code == 503 and mine(visit)[0]["status"] == "failed"


def test_who_can_pay_for_what(admin, clinic, visit, people, gateway):  # noqa: F811
    open_payments(admin, "sandbox")
    other = people("other")
    assert start(visit, consent=False).status_code == 422
    assert other.post("/api/payments", json=dict(appointment_id=visit.visit, consent=True)).status_code == 404
    asked = book(other, clinic.id, None if False else __import__("test_appointments").at(4), fee=500).json()
    r = other.post("/api/payments", json=dict(appointment_id=asked["id"], consent=True))
    assert r.status_code == 409 and "after the doctor accepts" in r.json()["detail"]
    sql("UPDATE appointments SET starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour' WHERE id = %s", visit.visit)
    assert start(visit).status_code == 409


def test_a_silent_gateway_takes_nothing(admin, visit, gateway):  # noqa: F811
    open_payments(admin, "sandbox")
    gateway.down = True
    r = start(visit)
    assert r.status_code == 503 and "No money was taken" in r.json()["detail"] and mine(visit)[0]["status"] == "failed"


# --- What proves a payment ---
def test_paid_after_the_gateway_confirms(paying, gateway, clinic, new_client):  # noqa: F811
    gateway.pay(paying.reference)
    server = new_client()
    assert tell(server, message(paying.reference)).status_code == 200
    item, = mine(paying)
    assert (item["status"], item["method"], item["transaction"]) == ("paid", "BKASH-BKash", f"B{paying.reference}")
    assert news(paying)[0] == "payment_received" and news(clinic)[0] == "payment_for_doctor"
    # The same message again changes nothing and tells nobody twice.
    for where in ("ipn", "return", "ipn"):
        tell(server, message(paying.reference), where)
    assert news(paying).count("payment_received") == 1 and len(log("payment.paid")) == 1
    assert set(gateway.connections) == {0}


def test_coming_back_from_the_gateway_proves_nothing(paying, gateway, new_client):
    """The page says VALID and even has a genuine signature, but the gateway knows of no payment."""
    r = tell(new_client(), message(paying.reference), "return")
    assert r.status_code == 303 and r.headers["location"] == f"http://localhost:3000/dashboard/payments#{paying.reference}"
    assert mine(paying)[0]["status"] == "pending"


@pytest.mark.parametrize("form", [
    lambda r: {"tran_id": r, "status": "VALID", "val_id": f"V{r}"},
    lambda r: signed("wrong password", tran_id=r, status="VALID", val_id=f"V{r}"),
    lambda r: message(r) | {"status": "FAILED"},
    lambda r: message(r) | {"val_id": "other"},
    lambda r: signed(amount="1") | {"tran_id": r, "status": "VALID", "val_id": f"V{r}"},  # signs only what does not matter
    lambda r: signed(tran_id=r, status="VALID") | {"val_id": f"V{r}"},
    lambda r: message("MDX" + "0" * 20),
    lambda r: message(r + "' OR 1=1--"),
    lambda r: {},
])
def test_forged_messages_do_nothing(paying, gateway, new_client, form):
    gateway.pay(paying.reference)
    before = len(gateway.calls)
    assert tell(new_client(), form(paying.reference)).status_code == 400
    back = tell(new_client(), form(paying.reference), "return")
    assert back.status_code == 303 and back.headers["location"] == "http://localhost:3000/dashboard/payments"
    assert mine(paying)[0]["status"] == "pending" and len(gateway.calls) == before


@pytest.mark.parametrize("changes,reason", [
    (dict(amount="5.00"), "mismatch"), (dict(amount="NaN"), "mismatch"), (dict(currency_type="USD"), "mismatch"),
    (dict(risk_level="1"), "risk"), (dict(risk_level=None), "risk"),
])
def test_odd_payments_wait_for_a_person(paying, gateway, new_client, admin, changes, reason):  # noqa: F811
    gateway.pay(paying.reference, **changes)
    tell(new_client(), message(paying.reference))
    assert mine(paying)[0]["status"] == "review" and "payment_received" not in news(paying)
    item, = admin.get("/api/admin/payments?state=waiting").json()["items"]
    assert item["review_reason"] == reason
    r = admin.post(f"/api/admin/payments/{item['id']}/accept", json={"password": PASSWORD})
    assert r.status_code == (200 if reason == "risk" else 409)


@pytest.mark.parametrize("changes", [dict(tran_id="MDX" + "A" * 20), dict(status="FAILED"), dict(status="PENDING"), dict(val_id="")])
def test_a_wrong_answer_is_not_a_payment(paying, gateway, new_client, changes):
    gateway.pay(paying.reference, **changes)
    tell(new_client(), message(paying.reference))
    assert mine(paying)[0]["status"] == "pending"


def test_one_validation_number_cannot_pay_twice(paying, gateway, new_client, clinic, people, admin):  # noqa: F811
    from test_appointments import at
    gateway.pay(paying.reference)
    tell(new_client(), message(paying.reference))
    other = people("other")
    asked = book(other, clinic.id, at(4), fee=500).json()
    act(clinic, asked, "accept", "doctor/")
    other.visit = asked["id"]
    second_ref = start(other).json()["payment"]["reference"]
    # The gateway's answer for the first payment, replayed for the second.
    gateway.paid["replay"] = gateway.paid[paying.reference]
    form = signed(tran_id=second_ref, status="VALID", val_id=f"V{paying.reference}")
    tell(new_client(), form)
    assert mine(other)[0]["status"] == "pending"
    with SessionLocal() as db:  # even if the gateway itself answered wrongly
        pid = sql("SELECT id FROM payments WHERE reference = %s", second_ref)[0][0]
        assert payments.settle(db, pid, gateway.paid[paying.reference]) == []
    assert mine(other)[0]["status"] == "pending"


def test_lost_message_is_found_by_asking(paying, gateway):
    assert paying.post(f"/api/payments/{paying.payment}/check", json={}).json()["status"] == "pending"
    gateway.pay(paying.reference)
    assert paying.post(f"/api/payments/{paying.payment}/check", json={}).json()["status"] == "paid"
    gateway.down = True
    assert paying.post(f"/api/payments/{paying.payment}/check", json={}).json()["status"] == "paid"


def test_late_payment_of_an_older_attempt(paying, gateway, new_client, admin):  # noqa: F811
    """The patient gave up, started again and paid both. One counts, the other goes back."""
    second_ref = start(paying).json()["payment"]["reference"]
    assert {p["reference"]: p["status"] for p in mine(paying)} == {paying.reference: "cancelled", second_ref: "pending"}
    gateway.pay(paying.reference), gateway.pay(second_ref)
    tell(new_client(), message(paying.reference)), tell(new_client(), message(second_ref))
    assert {p["reference"]: p["status"] for p in mine(paying)} == {paying.reference: "paid", second_ref: "review"}
    assert start(paying).status_code == 409
    gateway.refund_answers = [dict(APIConnect="DONE", status="processing", refund_ref_id="R1")]
    dup, = admin.get("/api/admin/payments?state=review").json()["items"]
    assert dup["review_reason"] == "duplicate"
    assert admin.post(f"/api/admin/payments/{dup['id']}/refund", json={"password": PASSWORD}).json()["status"] == "refund_pending"


def test_paid_just_before_trying_again(paying, gateway):
    gateway.pay(paying.reference)
    r = start(paying)
    assert r.status_code == 409 and "already paid" in r.json()["detail"] and len(mine(paying)) == 1


def test_failed_message_ends_the_attempt_and_real_money_still_counts(paying, gateway, new_client):
    tell(new_client(), message(paying.reference, "FAILED"))
    assert mine(paying)[0]["status"] == "failed"
    gateway.pay(paying.reference)
    tell(new_client(), message(paying.reference))
    assert mine(paying)[0]["status"] == "paid"


def test_ten_messages_at_once(paying, gateway, new_client):
    gateway.pay(paying.reference)
    clients = [new_client() for _ in range(5)]
    threads = [threading.Thread(target=tell, args=(c, message(paying.reference), w)) for c in clients for w in ("ipn", "return")]
    [t.start() for t in threads], [t.join() for t in threads]
    assert len(mine(paying)) == 1 and news(paying).count("payment_received") == 1 and len(log("payment.paid")) == 1


def test_five_starts_at_once_make_one_demo(admin, visit):  # noqa: F811
    open_payments(admin, "demo")
    answers = []
    threads = [threading.Thread(target=lambda: answers.append(start(visit).status_code)) for _ in range(5)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert answers == [201] * 5 and len(mine(visit)) == 1


# --- Refunds ---
def refund(admin, payment, password=PASSWORD):  # noqa: F811
    return admin.post(f"/api/admin/payments/{payment}/refund", json={"password": password})


@pytest.fixture
def paid(paying, gateway, new_client):
    gateway.pay(paying.reference)
    tell(new_client(), message(paying.reference))
    return paying


def test_cancelled_visit_needs_a_refund(paid, admin, clinic, gateway):  # noqa: F811
    assert admin.get("/api/admin/payments").json()["waiting"] == 0
    version = paid.get("/api/appointments").json()["upcoming"][0]["version"]
    assert act(paid, {"id": paid.visit, "version": version}, "cancel").status_code == 200
    assert mine(paid)[0]["needs_refund"] is True
    item, = admin.get("/api/admin/payments?state=waiting").json()["items"]
    assert refund(admin, item["id"], "wrong").status_code == 403 and mine(paid)[0]["status"] == "paid"
    gateway.refund_answers = [dict(APIConnect="DONE", status="success", refund_ref_id="R1"),
                              dict(APIConnect="DONE", status="processing", refund_ref_id="R1"),
                              dict(APIConnect="DONE", status="refunded", refund_ref_id="R1")]
    assert refund(admin, item["id"]).json()["status"] == "refund_pending"  # accepted is not yet refunded
    sent = gateway.calls[-1][2]
    assert (sent["refund_amount"], sent["bank_tran_id"]) == ("500.00", f"B{paid.reference}")
    assert "payment_refunded" not in news(paid)
    assert refund(admin, item["id"]).json()["status"] == "refund_pending" and "refund_ref_id" in gateway.calls[-1][2]
    assert refund(admin, item["id"]).json()["status"] == "refunded"
    assert news(paid)[0] == "payment_refunded" and refund(admin, item["id"]).status_code == 409


def test_refused_or_unanswered_refund(paid, admin, gateway):  # noqa: F811
    gateway.refund_answers = [dict(APIConnect="DONE", status="failed", errorReason="x")]
    assert refund(admin, paid.payment).status_code == 409 and mine(paid)[0]["status"] == "paid"
    gateway.down = True
    assert refund(admin, paid.payment).status_code == 503 and mine(paid)[0]["status"] == "refund_pending"
    # The first message may have worked. It is not sent again at once.
    gateway.down, sent = False, len(gateway.calls)
    assert refund(admin, paid.payment).status_code == 409 and len(gateway.calls) == sent
    later = "UPDATE payments SET updated_at = now() - interval '3 minutes'"
    sql(later)
    gateway.refund_answers = [dict(APIConnect="INACTIVE")]
    assert refund(admin, paid.payment).json()["status"] == "refund_pending"
    # Refused the second time: perhaps because the first one worked. It must not look like an ordinary paid payment again.
    sql(later)
    gateway.refund_answers = [dict(APIConnect="DONE", status="failed")]
    assert refund(admin, paid.payment).status_code == 409 and mine(paid)[0]["status"] == "refund_pending"


def test_unpaid_cannot_be_refunded(paying, admin):  # noqa: F811
    assert refund(admin, paying.payment).status_code == 409


# --- Who sees what ---
def test_nobody_else_sees_a_payment(paid, clinic, admin, people, new_client):  # noqa: F811
    other = people("other")
    assert mine(other) == [] and other.post(f"/api/payments/{paid.payment}/check", json={}).status_code == 404
    assert new_client().get("/api/payments").status_code == 401
    for path in ("", "?state=waiting"):
        assert other.get(f"/api/admin/payments{path}").status_code == 403 and clinic.get(f"/api/admin/payments{path}").status_code == 403
    text = admin.get("/api/admin/payments").text
    assert not any(w in text for w in ("Rahima", "rahima", "1712345678", "Dr.", "Chest"))
    shown = clinic.get("/api/doctor/appointments?view=upcoming").json()["items"][0]["payment"]
    assert shown == {"status": "paid", "mode": "sandbox"}
    assert not any(w in str(log()) for w in ("Rahima", "500", STORE))


def test_admin_sums_never_mix_demo_and_money(paid, admin):  # noqa: F811
    sql("INSERT INTO payments (id, reference, mode, visit_number, amount, status, paid_at) "
        "VALUES (gen_random_uuid(), 'MDXDtest', 'demo', 1, 777, 'paid', now())")
    assert admin.get("/api/admin/payments").json()["paid"] == {
        "sandbox": {"count": 1, "amount": 500}, "demo": {"count": 1, "amount": 777}}


def test_export_and_deleted_account(paid, admin):  # noqa: F811
    assert [p["reference"] for p in paid.get("/api/account/export").json()["payments"]] == [paid.reference]
    assert paid.post("/api/account/delete", json={"password": PASSWORD}).status_code == 200
    assert sql("SELECT patient_id, appointment_id, status FROM payments") == [(None, None, "paid")]
    item, = admin.get("/api/admin/payments?state=waiting").json()["items"]  # the money is not forgotten
    assert item["needs_refund"] is True


# --- The database's own rules ---
@pytest.mark.parametrize("change", [
    "amount = 10", "mode = 'demo'", "reference = 'x'", "status = 'pending'", "status = 'cancelled'",
    "gateway_validation_id = NULL", "gateway_validation_id = 'x'", "paid_at = now()", "currency = 'USD'", "visit_number = 9",
])
def test_facts_cannot_be_rewritten(paid, change):
    with pytest.raises(psycopg.Error):
        sql(f"UPDATE payments SET {change}")


@pytest.mark.parametrize("columns,values", [
    ("mode, status, paid_at", "'live', 'paid', now()"), ("mode, status, paid_at", "'sandbox', 'refunded', now()"),
    ("mode, gateway_validation_id", "'demo', 'V1'"), ("mode, status", "'demo', 'paid'"),
])
def test_no_paid_row_without_proof(columns, values):
    with pytest.raises(psycopg.errors.CheckViolation):
        sql(f"INSERT INTO payments (id, reference, visit_number, amount, {columns}) VALUES (gen_random_uuid(), 'r', 1, 100, {values})")


# --- Tidying and the wire ---
def test_old_attempts_are_tidied(admin, visit, gateway):  # noqa: F811
    open_payments(admin, "demo")
    start(visit)
    # created_at cannot be rewritten, so an old row is made instead
    sql("INSERT INTO payments (id, reference, mode, visit_number, amount, created_at) VALUES (gen_random_uuid(), 'MDXDold', 'demo', 1, 10, now() - interval '2 hours')")
    with SessionLocal() as db:
        payments.tidy(db)
    assert dict(sql("SELECT reference = 'MDXDold', status FROM payments")) == {True: "cancelled", False: "pending"}


def test_tidying_finds_a_lost_payment(paying, gateway):
    pid = sql("SELECT patient_id, doctor_id, appointment_id FROM payments")[0]
    sql("DELETE FROM payments")
    for ref, age in (("MDX" + "1" * 20, "1 hour"), ("MDX" + "2" * 20, "25 hours")):
        sql(f"INSERT INTO payments (id, reference, mode, patient_id, doctor_id, visit_number, amount, created_at) "
            f"VALUES (gen_random_uuid(), '{ref}', 'sandbox', {pid[0]}, {pid[1]}, 1, 500, now() - interval '{age}')")
    gateway.sessions["MDX" + "1" * 20] = {"total_amount": "500.00"}
    gateway.pay("MDX" + "1" * 20)
    with SessionLocal() as db:
        payments.tidy(db)
    assert dict(sql("SELECT reference, status FROM payments")) == {"MDX" + "1" * 20: "paid", "MDX" + "2" * 20: "cancelled"}


def test_the_real_request_checks_certificates_and_hides_the_password(monkeypatch, caplog):
    seen = {}
    real = httpx.Client

    def client(**kwargs):
        seen.update(kwargs)
        return real(transport=httpx.MockTransport(lambda r: (seen.update(url=str(r.url)), httpx.Response(500))[1]))

    monkeypatch.setattr(payments.httpx, "Client", client)
    settings.SSLCOMMERZ_STORE_PASSWORD = STORE
    with caplog.at_level("DEBUG"), pytest.raises(payments.GatewayError) as error:
        payments._ask_gateway("GET", "/validator/api/validationserverAPI.php", {"val_id": "V"}, "sandbox")
    assert seen["url"].startswith("https://sandbox.sslcommerz.com/") and seen["verify"] is not False
    assert STORE not in caplog.text and STORE not in repr(error.value)


def test_too_large_or_broken_forms(new_client):
    c = new_client()
    assert c.post("/api/payments/gateway/ipn", content=b"a=" + b"x" * 30_000).status_code == 413
    assert c.post("/api/payments/gateway/ipn", content=b"\xff\xfe=1").status_code == 400
    assert c.post("/api/payments/gateway/ipn", content="&".join(f"a{i}=1" for i in range(200))).status_code == 400
    limiter.clear()
    assert TEST_URL
