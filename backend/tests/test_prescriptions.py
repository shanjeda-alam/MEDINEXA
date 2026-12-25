"""Prescriptions: who may write one, that nothing issued can change, corrections, cancelling, and the printed file."""

import re
import threading
from datetime import timedelta

import psycopg
import pytest

from conftest import PASSWORD
from test_admin import admin, log, login, sql  # noqa: F401
from test_blood import people  # noqa: F401
from test_doctors import NOBODY, applicant, approve, doctor, make_applicant  # noqa: F401
from test_records import boss, friend, news, owner, service  # noqa: F401

from app import booking, prescriptions
from app.pdf_safety import check_pdf

MEDICINE = dict(name="Testmedicine", strength="250 mg", form="tablet", dose="1 tablet", frequency="1+0+1", duration="5 days", meal="after", instructions="পানি দিয়ে খাবেন")


def body(**changes):
    return dict(patient_name="Rahima Begum", patient_age=45, medicines=[MEDICINE], advice="Rest", checked=True, password=PASSWORD) | changes


def visit_id():
    return sql("SELECT id FROM appointments")[0][0]


def write(doctor, **changes):  # noqa: F811
    return doctor.post("/api/doctor/prescriptions", json=body(appointment_id=visit_id()) | changes)


@pytest.fixture
def issued(friend):  # noqa: F811
    r = write(friend)
    assert r.status_code == 201, r.text
    return r.json()


def mine(client):
    return client.get("/api/prescriptions").json()["items"]


def test_patient_reads_what_the_doctor_wrote(owner, friend, issued):  # noqa: F811
    item, = mine(owner)
    assert item["doctor_name"] == "Dr. Rahim Uddin" or item["doctor_name"]
    assert item["medicines"] == [MEDICINE] and (item["patient_name"], item["patient_age"], item["age_unit"]) == ("Rahima Begum", 45, "years")
    assert item["status"] == "active" and item["doctor_verified_now"] and item["bmdc_number"] and "password" not in item and "checked" not in item
    assert news(owner)[0] == "prescription_issued"


def test_only_verified_doctors(owner, friend, people, service, make_applicant):  # noqa: F811
    waiting = make_applicant("waiting", bmdc_number="888")
    for client in (owner, people("p"), waiting, service):
        assert write(client).status_code == 403
    service.post(f"/api/admin/users/{friend.id}/suspend", json=dict(reason="test case"))
    assert write(friend).status_code == 401 and mine(owner) == []


def test_only_for_a_visit_that_has_begun(owner, friend, service, make_applicant):  # noqa: F811
    for change in ("status = 'requested'", "status = 'cancelled'", "starts_at = now() + interval '1 day', ends_at = now() + interval '25 hours'",
                   "starts_at = now() - interval '100 days', ends_at = now() - interval '99 days'"):
        sql("UPDATE appointments SET status = 'confirmed', starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour'")
        sql(f"UPDATE appointments SET {change}")
        assert write(friend).status_code == 409, change
        assert friend.get("/api/doctor/prescriptions/visits").json() == []
    sql("UPDATE appointments SET status = 'completed', starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour'")
    other = make_applicant("other", bmdc_number="777")
    approve(service, other)
    login(other, other.email)
    assert write(other).status_code == 409  # another doctor's patient
    assert write(friend, appointment_id=99999).status_code == 409 and write(friend).status_code == 201


def test_password_is_needed_and_tries_are_limited(friend):  # noqa: F811
    codes = [write(friend, password="wrong-password").status_code for _ in range(7)]
    assert codes[:5] == [400] * 5 and codes[-1] == 429 and sql("SELECT count(*) FROM prescriptions") == [(0,)]


@pytest.mark.parametrize("bad", [
    dict(medicines=[]), dict(medicines=[MEDICINE] * 21), dict(checked=False), dict(patient_age=121), dict(patient_name=" "),
    *[dict(medicines=[{**MEDICINE, key: ""}]) for key in ("name", "strength", "dose", "frequency", "duration")],
    dict(medicines=[{**MEDICINE, "form": "magic"}]), dict(medicines=[{**MEDICINE, "dose": "1 → 2"}]), dict(medicines=[{**MEDICINE, "name": "<b>"}])])
def test_incomplete_or_unprintable_is_refused(friend, bad):  # noqa: F811
    assert write(friend, **bad).status_code == 422


def test_correction_keeps_the_old_one(owner, friend, issued):  # noqa: F811
    url = f"/api/doctor/prescriptions/{issued['id']}"
    changed = body(medicines=[{**MEDICINE, "strength": "125 mg"}])
    assert friend.post(f"{url}/correct", json=changed).status_code == 422  # a reason is needed
    new = friend.post(f"{url}/correct", json=changed | dict(reason="Wrong strength")).json()
    latest, old = mine(owner)
    assert (latest["id"], latest["replaces"], latest["status"]) == (new["id"], issued["id"], "active")
    assert (old["status"], old["replaced_by"], old["closed_reason"]) == ("superseded", new["id"], "Wrong strength")
    assert old["medicines"] == [MEDICINE] and latest["medicines"][0]["strength"] == "125 mg"
    assert friend.post(f"{url}/correct", json=changed | dict(reason="Again")).status_code == 409
    assert friend.post(f"{url}/cancel", json=dict(reason="Again", password=PASSWORD)).status_code == 409
    assert [r[0] for r in log() if r[0].startswith("prescription")] == ["prescription.issued", "prescription.corrected"]


def test_cancelling(owner, friend, issued):  # noqa: F811
    url = f"/api/doctor/prescriptions/{issued['id']}/cancel"
    assert friend.post(url, json=dict(reason="Wrong patient", password="nope-nope-1")).status_code == 400
    assert friend.post(url, json=dict(reason="Wrong patient", password=PASSWORD)).status_code == 200
    item, = mine(owner)
    assert (item["status"], item["closed_reason"]) == ("cancelled", "Wrong patient") and news(owner)[0] == "prescription_cancelled"


def test_patients_and_other_doctors_cannot_touch_it(owner, friend, issued, service, make_applicant, people):  # noqa: F811
    other = make_applicant("other", bmdc_number="777")
    approve(service, other)
    login(other, other.email)
    for what, data in (("correct", body(reason="Because")), ("cancel", dict(reason="Because", password=PASSWORD))):
        url = f"/api/doctor/prescriptions/{issued['id']}/{what}"
        assert owner.post(url, json=data).status_code == 403 and other.post(url, json=data).status_code == 404
    for client in (people("stranger"), other, service, friend):
        assert client.get(f"/api/prescriptions/{issued['id']}/pdf").status_code == 404
    for method in ("PUT", "PATCH", "DELETE", "POST"):
        assert owner.request(method, f"/api/prescriptions/{issued['id']}", json={}).status_code in (404, 405)
    assert mine(owner)[0]["status"] == "active"


@pytest.mark.parametrize("change", [
    "content = 'x'::bytea", "issued_at = now() - interval '1 day'", "patient_id = doctor_id", "id = gen_random_uuid()"])
def test_the_database_refuses_a_rewrite(issued, change):
    with pytest.raises(psycopg.errors.RaiseException, match="cannot be changed"):
        sql(f"UPDATE prescriptions SET {change}")


def test_the_database_refuses_to_reopen(friend, issued):  # noqa: F811
    friend.post(f"/api/doctor/prescriptions/{issued['id']}/cancel", json=dict(reason="Wrong patient", password=PASSWORD))
    with pytest.raises(psycopg.errors.RaiseException):
        sql("UPDATE prescriptions SET status = 'active', closed_at = NULL, closed_reason = NULL")


def test_two_corrections_at_once_make_one(friend, owner, issued):  # noqa: F811
    gate, codes = threading.Barrier(4), []

    def run():
        gate.wait()
        codes.append(friend.post(f"/api/doctor/prescriptions/{issued['id']}/correct", json=body(reason="Twice")).status_code)

    threads = [threading.Thread(target=run) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [201, 409, 409, 409] and len(mine(owner)) == 2


# --- The file ---
@pytest.mark.parametrize("language", ["en", "bn"])
def test_pdf_holds_the_right_medicine(owner, issued, language):  # noqa: F811
    r = owner.get(f"/api/prescriptions/{issued['id']}/pdf?language={language}")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and "attachment" in r.headers["content-disposition"]
    text = " ".join("".join(check_pdf(r.content)["text"]).split())
    assert "Testmedicine 250 mg" in text and "1+0+1" in text and "5 days" in text and issued["number"] in text


def test_closed_ones_say_so_on_every_page(owner, friend, issued):  # noqa: F811
    many = body(medicines=[{**MEDICINE, "name": f"Testmedicine{n}"} for n in range(20)], reason="More")
    new = friend.post(f"/api/doctor/prescriptions/{issued['id']}/correct", json=many).json()
    friend.post(f"/api/doctor/prescriptions/{new['id']}/cancel", json=dict(reason="Wrong patient", password=PASSWORD))
    pages = check_pdf(owner.get(f"/api/prescriptions/{new['id']}/pdf").content)["text"]
    assert len(pages) > 1 and all("CANCELLED - DO NOT USE" in p for p in pages)
    old = check_pdf(owner.get(f"/api/prescriptions/{issued['id']}/pdf").content)["text"]
    assert all("REPLACED BY A NEWER PRESCRIPTION - DO NOT USE" in p for p in old)


def test_a_misprinted_file_is_never_sent(owner, issued, monkeypatch):  # noqa: F811
    from app import prescription_pdf

    monkeypatch.setattr(prescription_pdf, "check_pdf", lambda data: {"text": ["Tsetmedicine 250 mg"]})
    r = owner.get(f"/api/prescriptions/{issued['id']}/pdf")
    assert r.status_code == 503 and "read the prescription on this page" in r.json()["detail"]


# --- When people leave, and privacy ---
def test_doctor_leaves_the_patient_keeps_it(owner, friend, issued):  # noqa: F811
    assert friend.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    item, = mine(owner)
    assert item["medicines"] == [MEDICINE] and item["doctor_name"] and item["doctor_verified_now"] is False


def test_ended_verification_is_shown(owner, friend, issued, service):  # noqa: F811
    version = sql("SELECT version FROM doctor_profiles WHERE user_id = %s", friend.id)[0][0]
    service.post(f"/api/admin/doctors/{friend.id}/revoke", json=dict(version=version, reason="Registration expired"))
    assert mine(owner)[0]["doctor_verified_now"] is False
    assert "no longer verified" in " ".join(check_pdf(owner.get(f"/api/prescriptions/{issued['id']}/pdf").content)["text"])


def test_patient_deletes_the_account(owner, friend, issued):  # noqa: F811
    friend.post(f"/api/doctor/prescriptions/{issued['id']}/correct", json=body(reason="Better"))
    assert owner.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    assert sql("SELECT count(*) FROM prescriptions") == [(0,)] and friend.get("/api/doctor/prescriptions").json()["items"] == []


def test_encrypted_exported_and_not_logged(owner, friend, issued, service):  # noqa: F811
    assert b"Testmedicine" not in bytes(sql("SELECT content FROM prescriptions")[0][0])
    assert owner.get("/api/account/export").json()["prescriptions"][0]["medicines"] == [MEDICINE]
    written = friend.get("/api/account/export").json()
    assert len(written["prescriptions_written"]) == 1 and "Testmedicine" not in str(written)
    hidden = "Testmedicine|250 mg|Rahima"
    assert not re.search(hidden, str(log()) + "".join(service.get(u).text for u in ("/api/admin/health", "/api/admin/audit", "/api/admin/appointments")))


def test_closed_service_stops_new_ones_but_not_corrections(owner, friend, issued, service):  # noqa: F811
    service.put("/api/admin/health/switch", json=dict(service="prescriptions", open=False))
    assert write(friend).status_code == 409 and len(mine(owner)) == 1
    assert friend.post(f"/api/doctor/prescriptions/{issued['id']}/correct", json=body(reason="Mistake")).status_code == 201


def test_email_is_neutral(owner, friend, monkeypatch):  # noqa: F811
    from app import mailer
    from app.config import settings

    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "M <no-reply@example.com>"
    sent = []
    monkeypatch.setattr(booking, "send_link_email", lambda *a: sent.append(a))
    write(friend)
    assert [(s[0], s[1]) for s in sent] == [("owner@example.com", "account_news")]
    assert not re.search("prescri|medicine|doctor|প্রেসক্রিপশন|ওষুধ", " ".join(mailer._TEXT["account_news", "en"]), re.I)
    assert prescriptions.AFTER_VISIT == timedelta(days=90)
