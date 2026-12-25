"""Medical records: who can see what, unsafe files, sharing that ends, deletion, download, and the stored data itself."""

import io
import re
import threading
import zipfile
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fpdf import FPDF
from PIL import Image

from conftest import PASSWORD
from test_admin import admin, log, login, sql  # noqa: F401
from test_blood import people  # noqa: F401
from test_doctors import NOBODY, doctor, make_applicant, applicant, approve, photo  # noqa: F401

from app import booking, pdf_safety, record_store, records
from app.config import settings
from app.rate_limit import limiter

DHAKA = timezone(timedelta(hours=6))
TODAY = str(datetime.now(DHAKA).date())
FORM = dict(category="lab_report", title="Blood test Secretword", record_date="2026-03-04", hospital="Hiddenhospital", doctor="Dr Hiddendoc", note="Private note")


def pdf(*lines, pages=1):
    doc = FPDF()
    doc.set_font("Helvetica", size=11)
    for _ in range(pages):
        doc.add_page()
        for line in lines or ("A test page",):
            doc.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(doc.output())


def raw_pdf(extra="", catalog=""):
    """A small hand-made PDF, so that unwanted parts can be put in."""
    parts = [f"<< /Type /Catalog /Pages 2 0 R {catalog} >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>", *([extra] if extra else [])]
    out, places = b"%PDF-1.7\n", []
    for n, part in enumerate(parts, 1):
        places.append(len(out))
        out += f"{n} 0 obj\n{part}\nendobj\n".encode()
    start = len(out)
    out += f"xref\n0 {len(parts) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{p:010d} 00000 n \n".encode() for p in places)
    return out + f"trailer << /Size {len(parts) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode()


def add(client, data=None, name="report.jpg", **changes):
    return client.post("/api/records", data={**FORM, **changes}, files=dict(file=(name, photo() if data is None else data)))


@pytest.fixture
def service(admin):  # noqa: F811
    for name in ("records", "lab_ai", "prescriptions"):
        assert admin.put("/api/admin/health/switch", json=dict(service=name, open=True)).status_code == 200
    return admin


@pytest.fixture
def owner(service, people):  # noqa: F811
    client = people("owner")
    client.record = add(client).json()["id"]
    return client


@pytest.fixture
def friend(service, doctor, owner):  # noqa: F811
    """A verified doctor whom the owner has a visit with."""
    sql("INSERT INTO appointments (patient_id, doctor_id, starts_at, ends_at, status, consent_at, shared_name) "
        "VALUES (%s, %s, now() - interval '2 hours', now() - interval '1 hour', 'confirmed', now(), 'Owner Shared Name')", owner.id, doctor.id)
    return doctor


def share(client, doctor_id, *ids, days=7, **changes):
    return client.post("/api/records/sharing", json=dict(
        record_ids=ids or [client.record], doctor_id=doctor_id, purpose="appointment", days=days, consent=True) | changes)


def shared(doctor):  # noqa: F811
    return doctor.get("/api/doctor/shared-records").json()


def open_page(doctor, share_id, page=1):  # noqa: F811
    return doctor.get(f"/api/doctor/shared-records/{share_id}/pages/{page}")


def news(client):
    return [n["kind"] for n in client.get("/api/notifications").json()["items"]]


# --- Closed until someone decides ---
def test_closed_by_default(patient, people):  # noqa: F811
    person = people("p")
    options = person.get("/api/auth/options").json()
    assert not (options["records"] or options["lab_ai"] or options["prescriptions"])
    r = add(person)
    assert r.status_code == 409 and "not open" in r.json()["detail"]


def test_cannot_open_without_a_key(admin):  # noqa: F811
    settings.RECORDS_ENCRYPTION_KEY = ""
    r = admin.put("/api/admin/health/switch", json=dict(service="records", open=True))
    assert r.status_code == 409 and "RECORDS_ENCRYPTION_KEY" in r.json()["detail"]
    assert admin.get("/api/admin/health").json()["key_set"] is False


def test_a_different_key_stops_the_start(service):
    from app.database import SessionLocal

    with SessionLocal() as db:
        record_store.check_key(db)
        record_store.check_key(db)
        settings.RECORDS_ENCRYPTION_KEY = "YW5vdGhlci1rZXktZm9yLXRlc3RzLTAxMjM0NTY3ODk="
        with pytest.raises(RuntimeError, match="not the key that was used before"):
            record_store.check_key(db)


def test_keys_must_differ():
    settings.RECORDS_ENCRYPTION_KEY = settings.DOCUMENT_ENCRYPTION_KEY
    with pytest.raises(RuntimeError, match="different key"):
        settings._validate()


def test_email_must_be_confirmed(service, patient):
    assert "confirm your email" in add(patient).json()["detail"]


# --- The owner's own records ---
def test_original_comes_back_exactly_and_views_are_clean(owner):
    camera = Image.Exif()
    camera[0x010F], camera[0x9286] = "SecretCamera", "SecretComment"
    data = photo("red", exif=camera)
    assert b"SecretCamera" in data
    record = add(owner, data, name="../../etc/Blood রিপোর্ট.exe").json()
    assert record["file_name"] == "Blood রিপোর্ট.jpg" and record["file_type"] == "jpg"
    r = owner.get(f"/api/records/{record['id']}/file")
    assert r.content == data and r.headers["content-disposition"].startswith("attachment")
    assert "no-store" in r.headers["cache-control"] and r.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in r.headers["content-security-policy"]
    seen = owner.get(f"/api/records/{record['id']}/pages/1")
    assert seen.headers["content-type"] == "image/jpeg" and b"Secret" not in seen.content


def test_pdf_pages(owner):
    data = pdf(pages=3)
    record = add(owner, data, name="scan.pdf").json()
    assert (record["pages"], record["file_type"]) == (3, "pdf")
    assert owner.get(f"/api/records/{record['id']}/file").content == data
    for page, code in ((1, 200), (3, 200), (0, 404), (4, 404)):
        assert owner.get(f"/api/records/{record['id']}/pages/{page}").status_code == code


def test_search_and_filters(owner):
    add(owner, category="scan", title="Chest এক্স-রে", hospital="City Clinic", doctor="", record_date="2025-01-01", note="")
    find = lambda **q: [i["title"] for i in owner.get("/api/records", params=q).json()["items"]]  # noqa: E731
    first, second = FORM["title"], "Chest এক্স-রে"
    assert find() == [first, second]  # newest document first
    assert find(category="scan") == [second] and find(q="CHEST এক্স") == [second] and find(q="private note") == [first]
    assert find(hospital="City Clinic") == [second] and find(doctor="Dr Hiddendoc") == [first]
    assert find(first="2026-01-01") == [first] and find(last="2025-12-31") == [second] and find(q="nothing") == []
    page = owner.get("/api/records").json()
    assert page["hospitals"] == ["City Clinic", "Hiddenhospital"] and page["used"]["records"] == 2


def test_details_can_change_the_file_cannot(owner):
    before = owner.get(f"/api/records/{owner.record}/file").content
    r = owner.put(f"/api/records/{owner.record}", json={**FORM, "title": "New title", "hospital": " "})
    assert (r.json()["title"], r.json()["hospital"]) == ("New title", None)
    assert owner.get(f"/api/records/{owner.record}/file").content == before


@pytest.mark.parametrize("bad", [dict(category="secret"), dict(title=" "), dict(title="<b>x</b>"), dict(record_date="2999-01-01"),
                                 dict(record_date="yesterday"), dict(title="x" * 121), dict(note="n" * 501)])
def test_bad_details(owner, bad):
    assert add(owner, **bad).status_code == 422
    assert owner.put(f"/api/records/{owner.record}", json={**FORM, **bad}).status_code == 422


# --- Nobody else ---
def test_every_route_refuses_strangers_admins_and_visitors(owner, people, new_client):  # noqa: F811
    from app.main import app

    stranger, visitor, seen = people("stranger"), new_client(), 0
    for path, methods in app.openapi()["paths"].items():
        if not path.startswith(("/api/records", "/api/prescriptions", "/api/doctor/shared", "/api/doctor/prescriptions", "/api/admin/health")):
            continue
        for method in methods:
            seen += 1
            url = path.replace("{record_id}", owner.record).replace("{page}", "1")
            url = re.sub(r"\{\w+\}", NOBODY, url)
            assert visitor.request(method, url, json={}).status_code == 401, path
            if "{record_id}" in path:
                body = {**FORM, "consent": True, "language": "en", "keep": [0], "correct": True}
                for client in (stranger, stranger.boss):
                    r = client.request(method, url, json=body)
                    assert r.status_code == 404 and "Secretword" not in r.text, (method, path, r.status_code)
            if path.startswith(("/api/doctor", "/api/admin")):
                assert stranger.request(method, url, json={}).status_code == 403, path
    assert seen == 27


@pytest.fixture(autouse=True)
def boss(request):
    """Lets the stranger test use the admin of the same database."""
    if "owner" in request.fixturenames and "people" in request.fixturenames:
        make = request.getfixturevalue("people")
        chief = request.getfixturevalue("service")
        original = make

        def again(name):
            client = original(name)
            client.boss = chief
            return client

        request.node.funcargs["people"] = again
    yield


def test_admin_sees_totals_only(owner, service):
    r = service.get("/api/admin/health")
    assert r.json() | dict(megabytes=0) == dict(key_set=True, scanner_set=False, records_open=True, lab_ai_open=True, prescriptions_open=True,
                                                records=1, patients=1, megabytes=0, max_megabytes=250, shares=0, prescriptions=0)
    text = "".join(service.get(u).text for u in (
        "/api/admin/health", "/api/admin/overview", f"/api/admin/users/{owner.id}", "/api/admin/audit"))
    assert not re.search("Secretword|Hidden|Private note|report.jpg", text)


def test_nothing_readable_is_stored(owner):
    with psycopg.connect(settings.DATABASE_URL) as conn:
        rows = conn.execute("SELECT m.*, f.encrypted FROM medical_records m JOIN record_files f ON f.record_id = m.id").fetchall()
    stored = b"".join(bytes(v) for row in rows for v in row if isinstance(v, (bytes, memoryview)))
    assert len(rows) == 2 and b"\xff\xd8\xff" not in stored and b"Secretword" not in stored and b"Hidden" not in stored
    assert not re.search("Secretword|Hidden|report.jpg", str(log()))


def test_rows_cannot_be_swapped(owner):
    """Someone who can write to the database still cannot show one person's file as another's."""
    other = add(owner, photo("blue"), title="Second one").json()["id"]
    sql("UPDATE record_files a SET encrypted = b.encrypted FROM record_files b WHERE a.record_id = %s AND b.record_id = %s AND a.part = b.part",
        owner.record, other)
    r = owner.get(f"/api/records/{owner.record}/file")
    assert r.status_code == 503 and "cannot be opened" in r.json()["detail"]


# --- Unsafe files ---
def bomb():
    out = io.BytesIO()
    Image.new("1", (30_000, 30_000)).save(out, "PNG")
    return out.getvalue()


@pytest.mark.parametrize("data,name", [
    (b"", "a.pdf"), (b"MZ\x90\x00 program", "report.pdf"), (b"<html><script>alert(1)</script>", "a.jpg"),
    (b"<svg xmlns='http://www.w3.org/2000/svg' onload='x()'/>", "a.png"), (b"PK\x03\x04zip", "a.pdf"), (b"GIF89a....", "a.gif"),
    (b"%PDF-1.7 not really", "a.pdf"), (b"\xff\xd8\xff broken", "a.jpg"), (photo()[:200], "cut.jpg"), (bomb(), "bomb.png"),
    (raw_pdf(catalog="/OpenAction << /S /JavaScript /JS (app.alert\\(1\\)) >>"), "js.pdf"),
    (raw_pdf(catalog="/OpenAction 4 0 R", extra="<< /S /Launch /F (cmd.exe) >>"), "launch.pdf"),
    (raw_pdf(catalog="/Names << /EmbeddedFiles 4 0 R >>", extra="<< /Names [] >>"), "attached.pdf"),
    (raw_pdf(catalog="/AcroForm << /XFA (x) >>"), "xfa.pdf"),
    (raw_pdf(catalog="/OpenAction << /S /GoToR /F (\\\\\\\\evil\\\\share) >>"), "remote.pdf"),
    (raw_pdf(catalog="/OpenAction << /S /J#61vaScript /J#53 (x) >>"), "hidden-name.pdf"),
    (pdf(pages=31), "long.pdf"),
], ids=lambda v: v if isinstance(v, str) else "")
def test_unsafe_files_are_refused(owner, data, name):
    r = add(owner, data, name=name)
    assert r.status_code == 400, r.text
    assert sql("SELECT count(*) FROM medical_records") == [(1,)]


def test_script_hidden_in_a_compressed_part_is_found(owner):
    """The words JavaScript and JS stand nowhere in this file as plain text."""
    import struct
    import zlib

    inner = b"1 0 2 60 3 110 4 180 "
    bodies = [b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>", b"<< /S /JavaScript /JS (x) >>"]
    text = b"".join(b.ljust(n) for b, n in zip(bodies, (60, 50, 70, 40)))
    packed = zlib.compress(inner + text)
    out = b"%PDF-1.7\n"
    first = len(out)
    out += b"5 0 obj\n<< /Type /ObjStm /N 4 /First %d /Filter /FlateDecode /Length %d >>\nstream\n" % (len(inner), len(packed)) + packed + b"\nendstream\nendobj\n"
    start = len(out)
    rows = [(0, 0, 65535)] + [(2, 5, n) for n in range(4)] + [(1, first, 0), (1, start, 0)]
    table = zlib.compress(b"".join(struct.pack(">BIH", *r) for r in rows))
    out += b"6 0 obj\n<< /Type /XRef /Size 7 /W [1 4 2] /Root 1 0 R /Filter /FlateDecode /Length %d >>\nstream\n" % len(table) + table
    out += b"\nendstream\nendobj\nstartxref\n%d\n%%%%EOF" % start
    assert b"JavaScript" not in out
    r = add(owner, out, name="a.pdf")
    assert r.status_code == 400 and "scripts" in r.json()["detail"], r.text


def test_locked_pdf_says_why(owner):
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf())))
    writer.encrypt("secret")
    out = io.BytesIO()
    writer.write(out)
    assert "password" in add(owner, out.getvalue(), name="a.pdf").json()["detail"]


def test_too_large(owner):
    assert add(owner, b"%PDF-" + b"0" * (5 * 1024 * 1024)).status_code == 413


def test_pdf_process_gets_no_secrets_and_is_stopped(monkeypatch):
    import subprocess

    seen = {}
    real = subprocess.run

    def watch(*args, **kwargs):
        seen.update(kwargs["env"])
        return real(*args, **kwargs)

    monkeypatch.setattr(pdf_safety.subprocess, "run", watch)
    assert pdf_safety.check_pdf(pdf())["pages"] == 1
    assert not [k for k in seen if re.search("SECRET|KEY|DATABASE|PASS|GROQ|SMTP", k)]
    monkeypatch.setattr(pdf_safety, "TIMEOUT", 0.01)
    with pytest.raises(pdf_safety.UnsafePdfError):
        pdf_safety.check_pdf(pdf())


def test_scanner(owner, monkeypatch):
    settings.CLAMAV_HOST, settings.CLAMAV_PORT = "127.0.0.1", 9  # nothing listens there
    r = add(owner)
    assert r.status_code == 503 and "cannot be checked" in r.json()["detail"]  # refused, not let through
    monkeypatch.setattr(record_store, "scan", lambda data: False)
    assert "virus scanner" in add(owner).json()["detail"]
    assert ("record.file_refused",) in [r[:1] for r in log()]


# --- Space ---
def test_space_limits(owner, monkeypatch):
    monkeypatch.setattr(records, "MAX_RECORDS", 2)
    assert add(owner).status_code == 201
    assert "space is full" in add(owner).json()["detail"]
    monkeypatch.setattr(records, "MAX_RECORDS", 100)
    settings.RECORDS_TOTAL_MB = 0
    assert add(owner).status_code == 503


def test_two_uploads_at_once_cannot_pass_the_limit(owner, monkeypatch):
    monkeypatch.setattr(records, "MAX_RECORDS", 3)
    gate, codes = threading.Barrier(5), []

    def run():
        gate.wait()
        codes.append(add(owner).status_code)

    threads = [threading.Thread(target=run) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [201, 201, 409, 409, 409]


def test_uploads_are_limited(owner):
    codes = {add(owner, b"no").status_code for _ in range(31)}
    assert codes == {400, 429}


# --- Sharing ---
def test_doctor_sees_nothing_until_shared(owner, friend):
    assert shared(friend) == []
    assert friend.get(f"/api/records/{owner.record}/pages/1").status_code == 404
    assert friend.get(f"/api/records/{owner.record}/file").status_code == 404


def test_shared_record(owner, friend):
    hidden = add(owner, title="Not shared").json()["id"]
    assert share(owner, friend.id).status_code == 201
    text = friend.get("/api/doctor/shared-records").text
    item, = shared(friend)
    assert item["title"] == FORM["title"] and "Private note" not in text and "report.jpg" not in text and hidden not in text and "Not shared" not in text
    r = open_page(friend, item["share_id"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert news(friend)[0] == "record_shared"
    mine, = owner.get("/api/records/sharing/list").json()
    assert (mine["state"], mine["opened_count"]) == ("active", 1) and mine["opened_at"]
    assert log("record.opened_by_doctor")[0][1] == friend.id


def test_a_share_link_belongs_to_one_doctor(owner, friend, service, make_applicant):  # noqa: F811
    share(owner, friend.id)
    share_id = shared(friend)[0]["share_id"]
    other = make_applicant("other", bmdc_number="777")
    approve(service, other)
    login(other, other.email)
    assert open_page(other, share_id).status_code == 404 and shared(other) == []
    assert owner.get(f"/api/doctor/shared-records/{share_id}/pages/1").status_code == 403


@pytest.mark.parametrize("end", ["stop", "time", "delete", "suspend_patient", "suspend_doctor", "revoke", "delete_account"])
def test_access_ends_at_once(owner, friend, service, end):
    share(owner, friend.id)
    share_id = shared(friend)[0]["share_id"]
    assert open_page(friend, share_id).status_code == 200
    if end == "stop":
        assert owner.delete(f"/api/records/sharing/{share_id}").status_code == 200
    elif end == "time":
        sql("UPDATE record_shares SET consent_at = now() - interval '8 days', expires_at = now() - interval '1 second'")
    elif end == "delete":
        assert owner.delete(f"/api/records/{owner.record}").status_code == 200
    elif end == "suspend_patient":
        service.post(f"/api/admin/users/{owner.id}/suspend", json=dict(reason="test case"))
    elif end == "suspend_doctor":
        service.post(f"/api/admin/users/{friend.id}/suspend", json=dict(reason="test case"))
    elif end == "revoke":
        version = sql("SELECT version FROM doctor_profiles WHERE user_id = %s", friend.id)[0][0]
        assert service.post(f"/api/admin/doctors/{friend.id}/revoke", json=dict(version=version, reason="Registration expired")).status_code == 200
        login(friend, friend.email)
    else:
        assert owner.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    r = open_page(friend, share_id)
    assert r.status_code in (401, 403, 404) and r.headers["content-type"] == "application/json"


def test_stopping_while_the_page_is_being_drawn(owner, friend, monkeypatch):
    share(owner, friend.id)
    share_id = shared(friend)[0]["share_id"]
    real = records.picture_of

    def slow(db, row, page):
        picture = real(db, row, page)
        assert owner.delete(f"/api/records/sharing/{share_id}").status_code == 200
        return picture

    monkeypatch.setattr(records, "picture_of", slow)
    assert open_page(friend, share_id).status_code == 404


def test_only_verified_doctors_the_patient_can_know(owner, friend, people, make_applicant):  # noqa: F811
    waiting = make_applicant("waiting", bmdc_number="888")
    for who in (waiting.id, people("p").id, owner.id, 99999):
        assert share(owner, who).status_code == 409
    stranger = people("s")
    stranger.record = add(stranger).json()["id"]
    assert share(stranger, friend.id).status_code == 409  # no visit, and this doctor is not public
    assert [d["id"] for d in owner.get("/api/records/sharing/doctors").json()] == [friend.id]


def test_only_own_records_can_be_shared(owner, friend, people):  # noqa: F811
    other = people("other")
    other.record = add(other).json()["id"]
    assert share(owner, friend.id, owner.record, other.record).status_code == 404
    assert sql("SELECT count(*) FROM record_shares") == [(0,)]


@pytest.mark.parametrize("bad", [dict(consent=False), dict(days=365), dict(purpose="curious"), dict(record_ids=[])])
def test_share_checks(owner, friend, bad):
    assert share(owner, friend.id, **bad).status_code == 422


def test_sharing_again_replaces_the_old_permission(owner, friend):
    share(owner, friend.id, days=30)
    share(owner, friend.id, days=1)
    item, = shared(friend)
    assert datetime.fromisoformat(item["expires_at"]) < booking.now() + timedelta(days=2)


def test_stop_and_delete_work_while_closed(owner, friend, service):
    share(owner, friend.id)
    service.put("/api/admin/health/switch", json=dict(service="records", open=False))
    share_id = owner.get("/api/records/sharing/list").json()[0]["id"]
    assert owner.get(f"/api/records/{owner.record}/file").status_code == 200
    assert owner.delete(f"/api/records/sharing/{share_id}").status_code == 200
    assert owner.delete(f"/api/records/{owner.record}").status_code == 200


# --- Deleting, forgetting, downloading ---
def test_delete_leaves_nothing(owner, friend):
    share(owner, friend.id)
    assert owner.delete(f"/api/records/{owner.record}").status_code == 200
    assert sql("SELECT (SELECT count(*) FROM record_files) + (SELECT count(*) FROM record_shares) + (SELECT count(*) FROM medical_records)") == [(0,)]
    assert owner.get(f"/api/records/{owner.record}/file").status_code == 404


def test_download_everything(owner, friend):
    second = pdf("Second")
    add(owner, second, name="b.pdf")
    share(owner, friend.id)
    box = zipfile.ZipFile(io.BytesIO(owner.get("/api/records/all/files").content))
    assert box.testzip() is None and [n[4:] for n in box.namelist()] == ["report.jpg", "b.pdf"] and box.read(box.namelist()[1]) == second
    data = owner.get("/api/account/export").json()
    assert data["medical_records"][0]["title"] == FORM["title"] and data["medical_records"][0]["note"] == "Private note"
    assert data["record_shares"][0]["purpose"] == "appointment"
    assert friend.get("/api/account/export").json()["medical_records"] == []


def test_without_the_key_the_rest_of_the_account_still_works(owner):
    settings.RECORDS_ENCRYPTION_KEY = ""
    assert owner.get("/api/records").json()["items"][0]["readable"] is False
    assert owner.get(f"/api/records/{owner.record}/file").status_code == 503
    assert owner.get("/api/account/export").json()["medical_records"][0]["readable"] is False
    assert owner.delete(f"/api/records/{owner.record}").status_code == 200


def test_old_permissions_are_forgotten(owner, friend):
    from app.database import SessionLocal

    share(owner, friend.id)
    sql("UPDATE record_shares SET consent_at = now() - interval '100 days', expires_at = now() - interval '95 days'")
    with SessionLocal() as db:
        records.clean_up(db)
    assert owner.get("/api/records/sharing/list").json() == []


def test_database_rules(owner, friend):
    share(owner, friend.id)
    for bad in ("UPDATE record_shares SET expires_at = now() + interval '1 year'", "UPDATE record_shares SET doctor_id = patient_id",
                "UPDATE medical_records SET category = 'x'", "UPDATE medical_records SET pages = 0"):
        with pytest.raises(psycopg.errors.CheckViolation):
            sql(bad)
    with pytest.raises(psycopg.errors.UniqueViolation):
        sql("INSERT INTO record_shares SELECT gen_random_uuid(), record_id, patient_id, doctor_id, purpose, consent_at, expires_at FROM record_shares")
