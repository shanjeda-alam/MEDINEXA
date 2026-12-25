"""Problems found in the production readiness audit, and checks that the fixes broke nothing."""

import asyncio
import io
import json
from types import SimpleNamespace

import psycopg
import pytest
from PIL import Image
from conftest import DB_DIR, TEST_URL

from app import image_safety, main
from app.database import engine
from test_doctors import applicant, approve, doctor, make_applicant  # noqa: F401
from test_admin import admin  # noqa: F401


def picture(mode="RGB", size=(600, 300), fmt="PNG", color=None, **save):
    out = io.BytesIO()
    Image.new(mode, size, color if color is not None else 0).save(out, fmt, **save)
    return out.getvalue()


# --- Input that the database cannot hold ---
@pytest.mark.parametrize("value", ["a\x00bcdef", "\\ud83d lone half"])
def test_unusable_text_is_a_clear_error(patient, value):
    body = json.dumps({"blood_group": "A+", "units_needed": 1, "hospital": "HOSP", "division": "Dhaka", "district": "Dhaka"})
    sent = json.dumps(value) if "\x00" in value else f'"{value}"'
    r = patient.post("/api/blood-requests", content=body.replace('"HOSP"', sent), headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["detail"]


def test_huge_number_is_a_clear_error(admin):  # noqa: F811
    assert admin.get(f"/api/admin/users/{2**63}").status_code == 422


def test_a_rejected_password_is_not_sent_back(new_client):
    r = new_client().post("/api/auth/login", json={"email": "not-an-email", "password": "my-secret-password"})
    assert r.status_code == 422 and "msg" in r.json()["detail"][0]
    assert "not-an-email" not in r.text.replace("value is not a valid email address", "") and "my-secret" not in r.text


# --- Connections are free while something slow runs ---
def test_ai_wait_holds_no_connection(patient, monkeypatch):
    seen = {}

    async def slow(message, **kwargs):
        seen["busy"] = engine.pool.checkedout()
        return "Rest.", "test", False, None

    monkeypatch.setattr(main, "generate_assistant_reply", slow)
    assert patient.post("/api/chat", json={"message": "Hello there"}).status_code == 200
    assert seen["busy"] == 0
    assert len(patient.get("/api/chat/history").json()) == 2


def test_signed_in_requests_wait_without_a_connection(patient, monkeypatch):
    """Otherwise requests waiting for a thread and threads waiting for a connection block each other."""
    from starlette.requests import Request

    from app.database import SessionLocal
    from app.security import get_current_user

    cookie = "; ".join(f"{c.name}={c.value}" for c in patient.cookies.jar)
    with SessionLocal() as db:
        user = get_current_user(Request({"type": "http", "headers": [(b"cookie", cookie.encode())]}), db)
        assert engine.pool.checkedout() == 0
        assert user.role == "patient" and engine.pool.checkedout() == 0


def test_every_route_returns_its_connection():
    import inspect

    from app.database import ReleasingRoute

    visits = main.appointments
    parts = (main.app, main.admin_router, main.admin_doctors_router, main.doctor_api.router,
             visits.patient_router, visits.doctor_router, visits.admin_router,
             main.blood.router, main.blood.admin_router,
             main.records.router, main.records.doctor_router, main.records.admin_router, main.lab.router,
             main.prescriptions.router, main.prescriptions.doctor_router,
             main.payments.router, main.payments.doctor_router, main.payments.admin_router,
             main.emergency.router, main.emergency.admin_router)
    ours = [r for part in parts for r in part.routes if hasattr(r, "dependant") and r.path.startswith("/api")]
    assert len(ours) == sum(len(methods) for methods in main.app.openapi()["paths"].values())
    assert [r.path for r in ours if not isinstance(r, ReleasingRoute)] == []
    assert [r.path for r in ours if not inspect.iscoroutinefunction(r.endpoint)
            and not hasattr(r.endpoint, "releases_connection")] == []


def test_connection_is_free_before_the_answer_is_built(patient, monkeypatch):
    from fastapi import routing

    seen, build = [], routing.serialize_response

    async def watch(**kwargs):
        seen.append(engine.pool.checkedout())
        return await build(**kwargs)

    monkeypatch.setattr(routing, "serialize_response", watch)
    for path in ("/api/auth/me", "/api/chat/history", "/api/blood-requests", "/api/notifications"):
        assert patient.get(path).status_code == 200
    assert seen == [0, 0, 0, 0]


def test_database_trouble_is_a_clear_answer(patient, monkeypatch):
    from sqlalchemy.exc import OperationalError

    def broken(*_):
        raise OperationalError("SELECT private", {}, Exception("host and password"))

    monkeypatch.setattr(main, "_user_with_profile", broken)
    r = patient.get("/api/account/export")
    assert r.status_code == 503 and "busy" in r.json()["detail"] and "private" not in r.text


def test_upload_wait_holds_no_connection(patient, monkeypatch):
    from app import doctor as doctor_api
    from test_doctors import save, upload

    save(patient)
    seen = {}

    async def slow(data):
        seen["busy"] = engine.pool.checkedout()
        return image_safety.sanitize_image(data)

    monkeypatch.setattr(doctor_api, "sanitize_upload", slow)
    assert upload(patient).status_code == 200
    assert seen["busy"] == 0


# --- Photos ---
def test_only_two_photos_are_decoded_at_once(monkeypatch):
    import threading
    import time

    now, most, lock = [0], [0], threading.Lock()

    def slow(data):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return data

    monkeypatch.setattr(image_safety, "sanitize_image", slow)

    async def many():
        await asyncio.gather(*(image_safety.sanitize_upload(b"x") for _ in range(10)))

    asyncio.run(many())
    assert most[0] == 2


@pytest.mark.parametrize("mode,fmt", [("RGB", "PNG"), ("RGBA", "PNG"), ("L", "PNG"), ("LA", "PNG"), ("P", "PNG"),
                                      ("1", "PNG"), ("I;16", "PNG"), ("RGB", "JPEG"), ("L", "JPEG"), ("CMYK", "JPEG"),
                                      ("RGB", "WEBP"), ("RGBA", "WEBP")])
def test_every_kind_of_photo_still_works(mode, fmt):
    clean = Image.open(io.BytesIO(image_safety.sanitize_image(picture(mode, (3000, 1500), fmt))))
    assert clean.format == "JPEG" and clean.mode == "RGB" and clean.size == (2048, 1024)


def test_rotation_and_transparency_are_kept():
    exif = Image.Exif()
    exif[0x0112] = 6
    turned = Image.open(io.BytesIO(image_safety.sanitize_image(picture("RGB", (3000, 1500), "JPEG", exif=exif))))
    assert turned.size == (1024, 2048) and not turned.getexif()
    clear = Image.open(io.BytesIO(image_safety.sanitize_image(picture("RGBA", (3000, 1500), color=(255, 0, 0, 0)))))
    assert clear.getpixel((500, 500)) == (255, 255, 255)


# --- Tables come only from the migration files ---
@pytest.fixture
def other_database(monkeypatch):
    """An empty local database that the app is pointed at."""
    from sqlalchemy import create_engine

    name = "medinexa_pytest_migration"
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    other = create_engine(url.replace("postgresql://", "postgresql+psycopg://"))
    monkeypatch.setattr(main, "engine", other)

    def run(*files):
        with psycopg.connect(url, autocommit=True) as conn:
            for file in files:
                conn.execute((DB_DIR / file).read_text())

    def ask(query):
        with psycopg.connect(url, autocommit=True) as conn:
            result = conn.execute(query)
            return result.fetchall() if result.description else None

    yield SimpleNamespace(run=run, ask=ask, engine=other)
    other.dispose()
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


M = [f"migrations/{n}.sql" for n in ("001_phase_1a", "002_phase_1", "003_phase_2", "004_phase_3", "005_phase_4", "006_phase_5", "007_phase_6", "008_phase_7")]


def start():
    async def once():
        async with main.lifespan(main.app):
            pass

    asyncio.run(once())


def test_starting_too_early_makes_no_tables(other_database):
    other_database.run("schema.sql", *M[:3])
    with pytest.raises(RuntimeError, match="not up to date.*doctor_profiles"):
        start()
    assert other_database.ask("SELECT to_regclass('public.doctor_profiles')") == [(None,)]


def test_empty_database_gives_the_same_clear_message(other_database):
    with pytest.raises(RuntimeError, match="not up to date"):
        start()


def test_tables_without_rules_are_found_and_repaired(other_database):
    from app.models import Base

    other_database.run("schema.sql", *M[:3])
    Base.metadata.create_all(bind=other_database.engine)  # what the earlier release did
    other_database.run(*M[3:])  # says success, but skips the tables that exist
    with pytest.raises(RuntimeError, match="safety rules are missing"):
        main._check_database_ready()
    other_database.run("repair_phase_3_tables.sql", *M[2:])
    main._check_database_ready()


def test_version_check_names_exactly_the_missing_files(other_database):
    """The deployment guide sends people here before any migration, so a wrong answer could leave tables open."""
    def answer():
        return other_database.ask((DB_DIR / "version_check.sql").read_text())[0]

    assert answer() == ("FRESH: no Medinexa tables", 0)
    other_database.run("schema.sql")
    assert answer() == ("BEFORE v1.0: run 001, 002, 003, 004, 005, 006, 007, 008", 7)
    for file, expected in zip(M, [
        ("BEFORE v1.0: run 001, 002, 003, 004, 005, 006, 007, 008", 7), ("PATIENT APP v1.0: run 003, 004, 005, 006, 007, 008", 8),
        ("PHASE 2: run 004, 005, 006, 007, 008", 11), ("PHASE 3: run 005, 006, 007, 008", 17), ("PHASE 4: run 006, 007, 008", 17),
        ("PHASE 5: run 007, 008", 21), ("PHASE 6: run 008", 26), ("PHASE 7: nothing to run", 29),
    ]):
        other_database.run(file)
        assert answer() == expected
    other_database.ask("DROP TRIGGER audit_logs_no_change ON audit_logs")
    assert answer()[0].startswith("STOP: tables without their safety rules")
    other_database.ask("DROP TABLE auth_tokens")
    assert answer()[0].startswith("STOP")


def test_repair_never_deletes_data(other_database):
    other_database.run("schema.sql", *M)
    other_database.ask("INSERT INTO users (full_name, email, password_hash) VALUES ('A', 'a@example.com', 'x')")
    other_database.ask("INSERT INTO notifications (user_id, kind) VALUES (1, 'doctor_applied')")
    with pytest.raises(psycopg.errors.RaiseException, match="holds data"):
        other_database.run("repair_phase_3_tables.sql")
    assert other_database.ask("SELECT count(*) FROM notifications") == [(1,)]
    assert other_database.ask("SELECT to_regclass('public.appointments') IS NOT NULL") == [(True,)]


# --- Honest and complete answers ---
def test_download_includes_notifications(doctor):  # noqa: F811
    kinds = [n["kind"] for n in doctor.get("/api/account/export").json()["notifications"]]
    assert kinds == ["doctor_applied", "doctor_approved"]


def test_website_knows_when_listings_are_hidden(admin, new_client):  # noqa: F811
    visitor = new_client()
    assert visitor.get("/api/auth/options").json()["doctor_listings"] is True
    admin.put("/api/admin/listings/visibility", json={"visible": False})
    assert visitor.get("/api/auth/options").json()["doctor_listings"] is False
    admin.put("/api/admin/listings/visibility", json={"visible": True})


@pytest.mark.parametrize("value,kept", [("https://example.org/a?b=1", True), ("HTTP://example.org", True),
                                        ("javascript:alert(1)", False), ("data:text/html,x", False),
                                        ("https://a.b/\" onclick=x", False), (None, False)])
def test_only_web_links_from_the_public_map(value, kept):
    from app.hospital_service import web_address

    assert web_address(value) == (value if kept else None)
