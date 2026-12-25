"""Tests need a throwaway PostgreSQL database. They refuse to touch anything else."""

import os
from pathlib import Path
from urllib.parse import urlsplit

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:55432/medinexa_pytest"
)
_parts = urlsplit(TEST_URL)
if _parts.hostname not in ("127.0.0.1", "localhost") or "test" not in _parts.path:
    raise RuntimeError(
        "TEST_DATABASE_URL must be a LOCAL database with 'test' in its name. "
        "These tests erase all data in it."
    )

# Set before app.config loads, so a real backend/.env can never be used here.
os.environ.update(
    APP_ENV="development",
    DATABASE_URL=TEST_URL,
    JWT_SECRET="pytest-only-secret-0123456789-0123456789",
    FRONTEND_ORIGIN="http://localhost:3000",
    COOKIE_SECURE="false",
    GROQ_API_KEY="",
    GROQ_VISION_MODEL="",
    SHOW_DOCTOR_CONTACT="false",
    SMTP_HOST="",
    SMTP_FROM="",
    DOCUMENT_ENCRYPTION_KEY="dGVzdC1vbmx5LWtleS0wMTIzNDU2Nzg5LTAxMjM0NTY=",
    RECORDS_ENCRYPTION_KEY="cmVjb3Jkcy10ZXN0LW9ubHkta2V5LTAxMjM0NTY3ODk=",
    CLAMAV_HOST="",
    TRUSTED_PROXY_HOPS="0",
)

import psycopg
import pytest
from fastapi.testclient import TestClient

DB_DIR = Path(__file__).resolve().parents[1] / "database"


@pytest.fixture(scope="session", autouse=True)
def database():
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        conn.execute((DB_DIR / "schema.sql").read_text())
        for path in sorted((DB_DIR / "migrations").glob("0*.sql")):
            if "rollback" not in path.name:
                conn.execute(path.read_text())
    yield


@pytest.fixture(autouse=True)
def clean_state(database):
    from app import data_service
    from app.config import settings
    from app.rate_limit import limiter

    before = dict(vars(settings))
    limiter.clear()
    data_service._blood_open = False
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE users, hidden_listings, site_settings, ambulance_providers RESTART IDENTITY CASCADE")
        # The log refuses this on purpose. Only a database superuser can switch the refusal off.
        conn.execute("SET session_replication_role = replica; TRUNCATE audit_logs RESTART IDENTITY")
    yield
    vars(settings).clear()
    vars(settings).update(before)


@pytest.fixture
def new_client():
    from app.main import app

    clients = []

    def make():
        client = TestClient(app, headers={"Origin": "http://localhost:3000"})
        client.__enter__()
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(new_client):
    return new_client()


PASSWORD = "Correct-Horse-9"


def register(client, email="patient@example.com", password=PASSWORD, name="Test Patient"):
    return client.post(
        "/api/auth/register",
        json=dict(full_name=name, email=email, password=password, confirm_password=password),
    )


@pytest.fixture
def patient(client):
    assert register(client).status_code == 201
    return client


@pytest.fixture
def mailbox(monkeypatch):
    """Turns email on and collects what would be sent: (to, purpose, token, language)."""
    from app.config import settings

    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "Medinexa <no-reply@example.com>"
    sent = []

    def fake_send(to, purpose, link, language="en"):
        sent.append((to, purpose, link.split("#token=")[1], language))
        return True

    monkeypatch.setattr("app.main.send_link_email", fake_send)
    return sent
