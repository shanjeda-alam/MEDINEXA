"""Doctor registration, verification by an admin, and the verified doctor's dashboard."""

import io
import re
import threading
from datetime import date, timedelta

import psycopg
import pytest
from PIL import Image

from conftest import PASSWORD, TEST_URL, register
from test_admin import admin, log, login, sql  # noqa: F401  (admin is a fixture)

DETAILS = dict(full_name="Dr. Test Applicant", phone="01712-345678", bmdc_type="medical", bmdc_number="A-012345",
               specialization="Cardiology", qualifications="MBBS, FCPS (Medicine)", experience_years=8,
               workplace="Test Clinic", workplace_address="12 Test Road, Dhaka", bio=None)
KINDS = ("bmdc_certificate", "degree", "identity")
CHECKS = dict(checked_bmdc=True, checked_identity=True, checked_qualifications=True)
CONSENT = dict(truthful=True, consent=True)
NOBODY = "00000000-0000-4000-8000-000000000000"


def photo(color="white", fmt="JPEG", **save):
    out = io.BytesIO()
    Image.new("RGB", (300, 200), color).save(out, fmt, **save)
    return out.getvalue()


def save(client, **changes):
    return client.put("/api/doctor/application", json={**DETAILS, **changes})


def upload(client, kind="identity", data=None, name="a.jpg"):
    return client.post("/api/doctor/documents", data=dict(kind=kind), files=dict(file=(name, data or photo())))


def submit(client):
    return client.post("/api/doctor/application/submit", json=CONSENT)


def confirm_email(user_id):
    sql("UPDATE users SET email_verified_at = now() WHERE id = %s", user_id)


def apply(client, **changes):
    assert save(client, **changes).status_code == 200
    for kind in KINDS:
        assert upload(client, kind).status_code == 200
    response = submit(client)
    assert response.status_code == 200, response.text
    return response.json()["profile"]["version"]


@pytest.fixture
def make_applicant(new_client):
    def make(name="applicant", **changes):
        client = new_client()
        client.email = f"{name}@example.com"
        client.id = register(client, client.email, name="Account Name").json()["user"]["id"]
        confirm_email(client.id)
        client.version = apply(client, **changes)
        return client

    return make


@pytest.fixture
def applicant(make_applicant):
    return make_applicant()


def approve(admin, client, **changes):  # noqa: F811
    return admin.post(f"/api/admin/doctors/{client.id}/approve", json={"version": client.version, **CHECKS, **changes})


@pytest.fixture
def doctor(admin, applicant):  # noqa: F811
    assert approve(admin, applicant).status_code == 200
    assert login(applicant, applicant.email).status_code == 200
    return applicant


def dashboard_routes():
    from app.main import app

    open_to_applicants = ("/api/doctor/application", "/api/doctor/documents")
    return [(m.upper(), path.replace("{time_off_id}", "1").replace("{appointment_id}", "1")
             .replace("{share_id}", NOBODY).replace("{prescription_id}", NOBODY).replace("{page}", "1")) for path, methods in app.openapi()["paths"].items()
            if path.startswith("/api/doctor/") and not path.startswith(open_to_applicants) for m in methods]


BODY = {**DETAILS, "hours": [], "start_date": str(date.today() + timedelta(days=3)),
        "end_date": str(date.today() + timedelta(days=4))}


# --- registration ---
def test_apply_gives_no_access(applicant):
    me = applicant.get("/api/auth/me").json()
    assert (me["role"], me["doctor_status"]) == ("patient", "pending")
    routes = dashboard_routes()
    assert len(routes) >= 9
    for method, path in routes:
        assert applicant.request(method, path, json=BODY).status_code == 403, path
    assert [r[0] for r in log()] == ["doctor.applied"]
    assert [n["kind"] for n in applicant.get("/api/notifications").json()["items"]] == ["doctor_applied"]


@pytest.mark.parametrize("changes", [
    dict(phone="12345"), dict(phone="+15551234567"), dict(phone="01212345678"), dict(bmdc_number="0"),
    dict(bmdc_number="AB123"), dict(bmdc_number="12; DROP"), dict(bmdc_type="assistant"), dict(full_name="  a "),
    dict(full_name="<script>x</script>"), dict(specialization="Wizard"), dict(experience_years=-1),
    dict(experience_years=71), dict(workplace=""), dict(qualifications="x" * 501), dict(bio="y" * 1001),
])
def test_bad_details_are_refused(patient, changes):
    assert save(patient, **changes).status_code == 422
    assert sql("SELECT count(*) FROM doctor_profiles") == [(0,)]


def test_details_are_normalised(patient):
    for phone in ("01712345678", "+8801712345678", "880 1712-345678"):
        assert save(patient, phone=phone).json()["profile"]["phone"] == "+8801712345678"
    for number in ("12345", "A-12345", "a 012345"):
        assert save(patient, bmdc_number=number).json()["profile"]["bmdc_number"] == "12345"


def test_extra_fields_change_nothing(patient):
    save(patient, status="approved", role="doctor", version=99, reviewed_by=1, user_id=5)
    assert sql("SELECT status, version, reviewed_by FROM doctor_profiles") == [("draft", 1, None)]
    assert patient.get("/api/auth/me").json()["role"] == "patient"


def test_everything_is_needed_before_sending(patient):
    assert submit(patient).status_code == 409 and upload(patient).status_code == 409
    save(patient)
    for kind in KINDS:
        assert submit(patient).status_code == 409
        upload(patient, kind)
    for body in ({}, dict(truthful=True), dict(truthful=True, consent=False)):
        assert patient.post("/api/doctor/application/submit", json=body).status_code == 422
    assert submit(patient).status_code == 200


def test_waiting_application_is_locked_until_withdrawn(applicant):
    assert save(applicant).status_code == 409 and upload(applicant).status_code == 409
    assert submit(applicant).status_code == 409
    assert applicant.post("/api/doctor/application/withdraw").json()["profile"]["status"] == "draft"
    assert save(applicant, workplace="Other Clinic").status_code == 200


def test_same_bmdc_number_only_once(applicant, new_client):
    second = new_client()
    register(second, "second@example.com")
    assert save(second, bmdc_number="12345").status_code == 409
    assert save(second, bmdc_number="12345", bmdc_type="dental").status_code == 200


def test_two_people_sending_the_same_number_at_once(new_client):
    clients = [new_client(), new_client()]
    for i, client in enumerate(clients):
        register(client, f"p{i}@example.com")
        save(client)
        for kind in KINDS:
            upload(client, kind)
    codes = []
    threads = [threading.Thread(target=lambda c=c: codes.append(submit(c).status_code)) for c in clients]
    [t.start() for t in threads], [t.join() for t in threads]
    assert sorted(codes) == [200, 409]


def test_registration_closed_without_a_key(patient):
    from app.config import settings

    settings.DOCUMENT_ENCRYPTION_KEY = ""
    assert patient.get("/api/auth/options").json()["doctor_registration"] is False
    assert save(patient).status_code == 503


@pytest.mark.parametrize("key", ["short", "not base64!!", "A" * 60])
def test_bad_key_stops_the_start(monkeypatch, key):
    from app.config import Settings

    monkeypatch.setenv("DOCUMENT_ENCRYPTION_KEY", key)
    with pytest.raises(RuntimeError, match="DOCUMENT_ENCRYPTION_KEY"):
        Settings()


def test_admin_cannot_apply(admin):  # noqa: F811
    assert save(admin).status_code == 409


def test_submitting_is_limited(patient):
    save(patient)
    codes = [submit(patient).status_code for _ in range(6)]
    assert codes == [409] * 5 + [429]


# --- documents ---
@pytest.mark.parametrize("data", [
    b"%PDF-1.7 fake", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"<html><script>1</script>", b"MZ\x90\x00", b"GIF89a", b"x"])
def test_only_real_photos_are_accepted(patient, data):
    save(patient)
    assert upload(patient, data=data, name="certificate.jpg").status_code == 400
    assert sql("SELECT count(*) FROM doctor_documents") == [(0,)]


def test_too_large_file(patient):
    save(patient)
    assert upload(patient, data=b"\xff\xd8" + b"0" * (5 * 1024 * 1024)).status_code == 413


def test_document_is_cleaned_encrypted_and_only_for_admins(admin, applicant, new_client):  # noqa: F811
    applicant.post("/api/doctor/application/withdraw")
    exif = Image.Exif()
    exif[0x010E] = "HIDDEN-MARK"
    upload(applicant, "identity", photo("red", exif=exif) + b"TRAILING-HTML<script>")
    submit(applicant)
    (stored,), = sql("SELECT encrypted FROM doctor_documents WHERE kind = 'identity'")
    assert b"JFIF" not in stored and b"HIDDEN" not in stored
    url = f"/api/admin/doctors/{applicant.id}/documents/identity"
    response = admin.get(url)
    assert response.headers["content-type"] == "image/jpeg" and "sandbox" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"
    assert Image.open(io.BytesIO(response.content)).getpixel((9, 9))[0] > 200
    assert b"HIDDEN" not in response.content and b"TRAILING" not in response.content
    assert new_client().get(url).status_code == 401 and applicant.get(url).status_code == 403
    assert [r[4] for r in log("doctor.document_viewed")] == ['{"document": "identity"}']


def test_removed_key_gives_a_clear_message(admin, applicant, monkeypatch):  # noqa: F811
    from app.config import settings

    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEY", "")
    user_id = applicant.get("/api/auth/me").json()["id"]
    r = admin.get(f"/api/admin/doctors/{user_id}/documents/identity")
    assert r.status_code == 500 and "DOCUMENT_ENCRYPTION_KEY" in r.json()["detail"]
    assert admin.get(f"/api/admin/doctors/{user_id}").status_code == 200


def test_swapped_document_does_not_open(admin, make_applicant):  # noqa: F811
    a, b = make_applicant("a"), make_applicant("b", bmdc_number="222")
    sql("UPDATE doctor_documents SET encrypted = (SELECT encrypted FROM doctor_documents WHERE user_id = %s AND "
        "kind = 'identity') WHERE user_id = %s AND kind = 'identity'", a.id, b.id)
    assert admin.get(f"/api/admin/doctors/{a.id}/documents/identity").status_code == 200
    assert admin.get(f"/api/admin/doctors/{b.id}/documents/identity").status_code == 500


def test_admin_cannot_read_a_draft(admin, patient):  # noqa: F811
    save(patient)
    upload(patient)
    user_id = patient.get("/api/auth/me").json()["id"]
    assert admin.get(f"/api/admin/doctors/{user_id}").status_code == 404
    assert admin.get(f"/api/admin/doctors/{user_id}/documents/identity").status_code == 404


def test_old_documents_are_deleted(admin, make_applicant):  # noqa: F811
    good, bad, fresh = make_applicant("good"), make_applicant("bad", bmdc_number="2"), make_applicant("fresh", bmdc_number="3")
    approve(admin, good)
    admin.post(f"/api/admin/doctors/{bad.id}/reject", json=dict(version=bad.version, reason="Photo is not readable"))
    admin.get("/api/admin/doctors")
    assert sql("SELECT count(*) FROM doctor_documents") == [(9,)]
    sql("UPDATE doctor_profiles SET reviewed_at = now() - interval '40 days' WHERE reviewed_at IS NOT NULL")
    admin.get("/api/admin/doctors")
    left = {(u, k) for u, k in sql("SELECT user_id, kind FROM doctor_documents")}
    assert left == {(good.id, "bmdc_certificate"), (good.id, "degree"), *((fresh.id, k) for k in KINDS)}
    assert log("doctor.documents_expired")[0][4] == '{"count": 4}'


# --- verification ---
def test_approval_makes_a_doctor(admin, applicant):  # noqa: F811
    assert admin.get("/api/admin/doctors").json()["waiting"] == 1
    seen = admin.get(f"/api/admin/doctors/{applicant.id}").json()
    assert seen["bmdc_number"] == "12345" and len(seen["documents"]) == 3 and "encrypted" not in str(seen)
    assert approve(admin, applicant).json()["status"] == "approved"
    assert applicant.get("/api/auth/me").status_code == 401  # the old session ended
    assert login(applicant, applicant.email).json()["user"]["role"] == "doctor"
    assert applicant.get("/api/doctor/overview").json()["profile"]["status"] == "approved"
    assert [r[0] for r in log()] == ["admin.signed_in", "doctor.applied", "doctor.application_viewed", "doctor.approved"]
    text = str(log())
    assert "applicant@example.com" not in text and "Applicant" not in text and "1712" not in text


@pytest.mark.parametrize("missing", list(CHECKS))
def test_every_check_must_be_stated(admin, applicant, missing):  # noqa: F811
    assert approve(admin, applicant, **{missing: False}).status_code == 422
    assert applicant.get("/api/auth/me").json()["role"] == "patient"


def test_admin_approves_only_what_they_saw(admin, applicant):  # noqa: F811
    old = applicant.version
    applicant.post("/api/doctor/application/withdraw")
    applicant.version = apply(applicant, qualifications="MBBS, Professor of Everything")
    assert approve(admin, applicant, version=old).status_code == 409
    assert approve(admin, applicant).status_code == 200


@pytest.mark.parametrize("problem", ["email_verified_at = NULL", "suspended_at = now()", "role = 'admin'"])
def test_unsuitable_accounts_cannot_be_approved(admin, applicant, problem):  # noqa: F811
    sql(f"UPDATE users SET {problem} WHERE id = %s", applicant.id)
    assert approve(admin, applicant).status_code == 409


def test_rejection_explains_and_allows_another_try(admin, applicant, new_client):  # noqa: F811
    url = f"/api/admin/doctors/{applicant.id}/reject"
    assert admin.post(url, json=dict(version=applicant.version, reason=" no ")).status_code == 422
    assert admin.post(url, json=dict(version=applicant.version, reason="The certificate is not readable")).status_code == 200
    mine = applicant.get("/api/doctor/application").json()["profile"]
    assert (mine["status"], mine["decision_reason"]) == ("rejected", "The certificate is not readable")
    assert applicant.get("/api/auth/me").json()["role"] == "patient"
    assert "readable" not in str(log())
    assert approve(admin, applicant).status_code == 409  # must be sent again first
    other = new_client()
    register(other, "other@example.com")
    assert save(other).status_code == 200  # the number is free again
    applicant.version = apply(applicant)
    assert approve(admin, applicant).status_code == 200


def test_nobody_approves_themselves(applicant, doctor, admin):  # noqa: F811
    for path in ("approve", "reject", "revoke", "changes/approve"):
        assert doctor.post(f"/api/admin/doctors/{doctor.id}/{path}",
                           json=dict(version=1, reason="some reason", checked_changes=True, **CHECKS)).status_code == 403
    me = admin.get("/api/auth/me").json()["id"]
    sql("INSERT INTO doctor_profiles (user_id, status, full_name, phone, bmdc_type, bmdc_number, specialization, "
        "qualifications, experience_years, workplace, workplace_address) VALUES (%s, 'pending', 'x', 'x', 'medical', "
        "'999', 'x', 'x', 1, 'x', 'x')", me)
    assert admin.post(f"/api/admin/doctors/{me}/approve", json=dict(version=1, **CHECKS)).status_code == 409


def test_revoking_ends_access_at_once(admin, doctor):  # noqa: F811
    version = doctor.get("/api/doctor/overview").json()["profile"]["version"]
    url = f"/api/admin/doctors/{doctor.id}/revoke"
    assert admin.post(url, json=dict(version=version, reason="BMDC registration has expired")).status_code == 200
    assert doctor.get("/api/doctor/overview").status_code == 401
    assert login(doctor, doctor.email).json()["user"]["role"] == "patient"
    assert doctor.get("/api/doctor/overview").status_code == 403
    assert log()[-1][0] == "doctor.revoked"


# --- dashboard protection ---
def test_role_without_approval_opens_nothing(patient, doctor):
    # As if someone changed only one of the two facts in the database.
    sql("UPDATE users SET role = 'doctor' WHERE id = (SELECT id FROM users WHERE email = 'patient@example.com')")
    for method, path in dashboard_routes():
        assert patient.request(method, path, json=BODY).status_code == 403, path
    assert doctor.get("/api/doctor/schedule").status_code == 200
    for status in ("draft", "pending", "rejected", "revoked"):
        sql("UPDATE doctor_profiles SET status = %s", status)
        assert doctor.get("/api/doctor/schedule").status_code == 403, status


def test_suspended_and_foreign_requests(admin, doctor, new_client):  # noqa: F811
    evil = {"Origin": "https://evil.example"}
    for method, path in dashboard_routes():
        assert new_client().request(method, path, json=BODY).status_code == 401, path
        assert admin.request(method, path, json=BODY).status_code == 403, path
        if method != "GET":
            assert doctor.request(method, path, json=BODY, headers=evil).status_code == 403, path
    sql("UPDATE users SET suspended_at = now() WHERE id = %s", doctor.id)
    for method, path in dashboard_routes():
        assert doctor.request(method, path, json=BODY).status_code == 403, path
    assert login(doctor, doctor.email).status_code == 403


def test_verified_facts_need_review(admin, doctor):  # noqa: F811
    new = {**DETAILS, "qualifications": "MBBS, MD (Cardiology)"}
    profile = doctor.put("/api/doctor/changes", json=new).json()
    assert profile["qualifications"] == DETAILS["qualifications"]
    assert profile["pending_changes"] == {"qualifications": "MBBS, MD (Cardiology)"}
    assert admin.get("/api/admin/doctors?state=changes").json()["changes_waiting"] == 1
    url = f"/api/admin/doctors/{doctor.id}/changes"
    assert admin.post(f"{url}/approve", json=dict(version=profile["version"] - 1, checked_changes=True)).status_code == 409
    assert admin.post(f"{url}/approve", json=dict(version=profile["version"], checked_changes=True)).status_code == 200
    now = doctor.get("/api/doctor/overview").json()["profile"]
    assert now["qualifications"] == "MBBS, MD (Cardiology)" and now["pending_changes"] is None
    second = doctor.put("/api/doctor/changes", json={**new, "workplace": "Grand Hospital"}).json()
    admin.post(f"{url}/reject", json=dict(version=second["version"], reason="No proof of this workplace"))
    now = doctor.get("/api/doctor/overview").json()["profile"]
    assert now["workplace"] == "Test Clinic" and now["decision_reason"] == "No proof of this workplace"
    assert doctor.put("/api/doctor/changes", json=new).status_code == 409  # nothing different
    assert [r[0] for r in log()][-4:] == ["doctor.changes_requested", "doctor.changes_approved",
                                          "doctor.changes_requested", "doctor.changes_rejected"]


def test_contact_cannot_smuggle_verified_facts(doctor):
    body = dict(phone="01812345678", workplace_address="New Road 5", bio="Hello", bmdc_number="777", status="approved",
                qualifications="Professor", full_name="Someone Else")
    profile = doctor.put("/api/doctor/contact", json=body).json()
    assert profile["phone"] == "+8801812345678" and profile["bio"] == "Hello"
    assert (profile["bmdc_number"], profile["qualifications"], profile["full_name"]) == (
        "12345", DETAILS["qualifications"], DETAILS["full_name"])
    assert save(doctor, bmdc_number="777").status_code == 409


def hours(day, start, end, slot=20):
    return dict(weekday=day, start_time=start, end_time=end, slot_minutes=slot)


def test_schedule(doctor):
    good = [hours(0, "09:00", "12:00"), hours(0, "12:00", "13:00", 30), hours(6, "17:00", "21:30", 15)]
    saved = doctor.put("/api/doctor/schedule", json=dict(hours=good)).json()
    assert saved["hours"] == good and saved["visible_to_patients"] is False
    for bad in ([hours(0, "09:00", "12:00"), hours(0, "11:59", "13:00")], [hours(1, "12:00", "09:00")],
                [hours(1, "09:00", "09:10")], [hours(7, "09:00", "10:00")], [hours(1, "09:00", "10:00", 7)]):
        assert doctor.put("/api/doctor/schedule", json=dict(hours=bad)).status_code == 422
    assert doctor.get("/api/doctor/schedule").json()["hours"] == good


def test_time_off(doctor, admin, make_applicant):  # noqa: F811
    day = lambda n: str(date.today() + timedelta(days=n))
    add = lambda c, a, b: c.post("/api/doctor/time-off", json=dict(start_date=day(a), end_date=day(b)))
    saved = add(doctor, 5, 9).json()["time_off"]
    assert add(doctor, 9, 12).status_code == 409 and add(doctor, -5, 1).status_code == 422 and add(doctor, 8, 6).status_code == 422
    other = make_applicant("other", bmdc_number="4")
    approve(admin, other), login(other, other.email)
    other.delete(f"/api/doctor/time-off/{saved[0]['id']}")
    assert len(doctor.get("/api/doctor/schedule").json()["time_off"]) == 1
    assert other.get("/api/doctor/schedule").json() == dict(hours=[], time_off=[], visible_to_patients=False)
    assert doctor.delete(f"/api/doctor/time-off/{saved[0]['id']}").json()["time_off"] == []


def test_doctor_cannot_reach_patient_or_admin_data(doctor, patient):
    patient.post("/api/chat", json=dict(message="Find a cardiologist"))
    patient.put("/api/auth/profile", json=dict(area="SecretArea"))
    assert doctor.get("/api/chat/history").json() == [] and doctor.get("/api/blood-requests").json() == []
    assert "SecretArea" not in doctor.get("/api/account/export").text
    assert doctor.get("/api/admin/users").status_code == 403


# --- notifications, export, deletion ---
def test_notifications_are_private(doctor, patient):
    kinds = [n["kind"] for n in doctor.get("/api/notifications").json()["items"]]
    assert kinds == ["doctor_approved", "doctor_applied"]
    assert patient.get("/api/notifications").json() == dict(unread=0, items=[], next_before=None)
    patient.post("/api/notifications/read")
    assert doctor.get("/api/notifications").json()["unread"] == 2
    doctor.post("/api/notifications/read")
    assert doctor.get("/api/notifications").json()["unread"] == 0


def test_decision_email_gives_nothing_away(admin, applicant, monkeypatch):  # noqa: F811
    from app import mailer
    from app.config import settings

    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "Medinexa <no-reply@example.com>"
    sent = []

    class Server:
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None
        send_message = lambda self, m: sent.append(m)

    monkeypatch.setattr(mailer, "connect", Server)
    admin.post(f"/api/admin/doctors/{applicant.id}/reject", json=dict(version=applicant.version, reason="Private reason"))
    text = sent[0]["Subject"] + sent[0].get_content()
    assert sent[0]["To"] == applicant.email and re.search("[\u0980-\u09ff]", text)
    assert not re.search("reject|approv|Private", text, re.I)


def test_export_and_deletion_cover_doctor_data(doctor):
    doctor.put("/api/doctor/schedule", json=dict(hours=[hours(1, "09:00", "10:00")]))
    data = doctor.get("/api/account/export").json()["doctor"]
    assert data["bmdc_number"] == "12345" and len(data["documents"]) == 3 and data["schedule"]["hours"]
    assert doctor.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    for table in ("doctor_profiles", "doctor_documents", "doctor_availability", "notifications"):
        assert sql(f"SELECT count(*) FROM {table}") == [(0,)], table


def test_migration_keeps_older_data():
    """Phase 1 and 2 data goes through 004 twice, unchanged."""
    from conftest import DB_DIR

    name = "medinexa_pytest_upgrade"
    base = TEST_URL.rsplit("/", 1)[0]
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name}")
        conn.execute(f"CREATE DATABASE {name}")
    read = lambda f: (DB_DIR / "migrations" / f).read_text()
    with psycopg.connect(f"{base}/{name}", autocommit=True) as conn:
        for text in ((DB_DIR / "schema.sql").read_text(), read("001_phase_1a.sql"), read("002_phase_1.sql"), read("003_phase_2.sql")):
            conn.execute(text)
        conn.execute("INSERT INTO users (full_name, email, password_hash, role) VALUES ('P','p@x','h','patient'),('A','a@x','h','admin')")
        conn.execute("INSERT INTO chat_history (patient_id, sender, message) VALUES (1, 'user', 'hello')")
        conn.execute("INSERT INTO audit_logs (actor_role, action) VALUES ('server', 'user.role_changed')")
        conn.execute("INSERT INTO hidden_listings (external_key, reason) VALUES ('k', 'reason')")
        look = lambda: [conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
                        for t in ("users", "chat_history", "audit_logs", "hidden_listings")]
        before = look()
        conn.execute(read("004_phase_3.sql"))
        conn.execute(read("004_phase_3.sql"))
        assert look() == before
        assert conn.execute("SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace "
                            "AND relkind = 'r' AND NOT relrowsecurity").fetchone() == (0,)
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name}")
