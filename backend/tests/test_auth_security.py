import jwt
import psycopg
import pytest

from app.config import Settings, settings
from conftest import PASSWORD, TEST_URL, register


def blood(client):
    return client.post(
        "/api/blood-requests",
        json=dict(blood_group="O+", units_needed=1, hospital="Test", division="Dhaka", district="Dhaka"),
    )


def test_logout_ends_copied_cookie(patient, new_client):
    stolen = patient.cookies["medinexa_session"]
    assert patient.post("/api/auth/logout").status_code == 200
    assert new_client().get("/api/auth/me", cookies={"medinexa_session": stolen}).status_code == 401


def test_old_and_forged_tokens_are_refused(patient, new_client):
    for claims, key in (
        ({"sub": "1"}, settings.JWT_SECRET),
        ({"sub": "1", "tv": 0}, "dev-insecure-change-me-in-env-000000"),
        ({"sub": "abc", "tv": 0}, settings.JWT_SECRET),
    ):
        cookie = {"medinexa_session": jwt.encode(claims, key)}
        assert new_client().get("/api/auth/me", cookies=cookie).status_code == 401


def test_login_limit_and_good_login_still_works(patient, new_client):
    other = new_client()
    body = dict(email="patient@example.com", password="wrong")
    codes = [other.post("/api/auth/login", json=body).status_code for _ in range(7)]
    assert codes == [401] * 5 + [429] * 2
    blocked = other.post("/api/auth/login", json=body)
    assert int(blocked.headers["retry-after"]) > 0


def test_good_logins_are_not_limited(patient):
    body = dict(email="patient@example.com", password=PASSWORD)
    assert {patient.post("/api/auth/login", json=body).status_code for _ in range(12)} == {200}


def test_forwarded_ip_only_trusted_from_configured_proxy(client):
    def try_from(ip, email):
        return client.post(
            "/api/auth/login", json=dict(email=email, password="x"), headers={"X-Forwarded-For": ip}
        ).status_code

    # Not behind a proxy: a faked header must not reset the limit.
    codes = [try_from(f"9.9.9.{i}", "a@example.com") for i in range(7)]
    assert codes[-1] == 429
    settings.TRUSTED_PROXY_HOPS = 1
    assert [try_from(f"spoof, 8.8.8.{i}", "b@example.com") for i in range(7)] == [401] * 7
    assert [try_from(f"1.1.1.{i}, 7.7.7.7", "c@example.com") for i in range(7)][-1] == 429


def test_long_password_is_explained(client):
    for password in ("x" * 80, "পাসওয়ার্ড" * 4):
        response = register(client, password=password)
        assert response.status_code == 422 and "too long" in response.text


def test_date_of_birth_must_be_real(patient):
    put = lambda dob: patient.put("/api/auth/profile", json=dict(date_of_birth=dob)).status_code
    assert (put("2090-01-01"), put("1850-01-01"), put("2001-05-04")) == (422, 422, 200)


def test_patients_cannot_see_each_other(new_client):
    a, b = new_client(), new_client()
    register(a, "a@example.com"), register(b, "b@example.com")
    blood(a), a.post("/api/chat", json=dict(message="Find a cardiologist"))
    assert b.get("/api/blood-requests").json() == [] and b.get("/api/chat/history").json() == []


def test_other_sites_are_blocked(patient):
    response = patient.post("/api/auth/logout", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    preflight = patient.options(
        "/api/auth/me",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_security_headers(client):
    headers = client.get("/api/health").headers
    assert headers["x-content-type-options"] == "nosniff" and headers["cache-control"] == "no-store"


def test_health_hides_database_errors(client, monkeypatch):
    from app.database import get_db
    from app.main import app

    class Broken:
        def execute(self, *_):
            raise RuntimeError("password=topsecret host=db.internal")

    app.dependency_overrides[get_db] = lambda: Broken()
    try:
        response = client.get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503 and "topsecret" not in response.text


@pytest.mark.parametrize(
    "env",
    [
        dict(JWT_SECRET=""),
        dict(JWT_SECRET="short"),
        dict(APP_ENV="production", FRONTEND_ORIGIN="http://medinexa-ai.tech", COOKIE_SECURE="true"),
        dict(APP_ENV="production", FRONTEND_ORIGIN="https://medinexa-ai.tech", COOKIE_SECURE="false"),
        dict(APP_ENV="prod"),
        dict(SMTP_SECURITY="tls"),
        dict(APP_ENV="production", FRONTEND_ORIGIN="https://medinexa-ai.tech", COOKIE_SECURE="true",
             SMTP_HOST="mail.example.com", SMTP_FROM="a@example.com", SMTP_SECURITY="none"),
    ],
)
def test_unsafe_settings_refuse_to_start(monkeypatch, env):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        Settings()


def test_public_database_role_reads_nothing(patient):
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(
            "DO $$ BEGIN CREATE ROLE rls_probe; EXCEPTION WHEN duplicate_object THEN NULL; END $$"
        )
        conn.execute("GRANT USAGE ON SCHEMA public TO rls_probe")
        # Even if grants came back by mistake, row-level security still hides every row.
        conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO rls_probe")
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1
        conn.execute("SET ROLE rls_probe")
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_missing_migration_is_reported(client):
    from app.main import _check_database_ready

    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute("ALTER TABLE chat_history DISABLE ROW LEVEL SECURITY")
        settings.APP_ENV = "production"
        try:
            with pytest.raises(RuntimeError, match="chat_history"):
                _check_database_ready()
        finally:
            conn.execute("ALTER TABLE chat_history ENABLE ROW LEVEL SECURITY")
    _check_database_ready()


def test_google_sign_in_is_gone(client):
    for path in ("supabase-session", "link-account", "recover-account"):
        assert client.post(f"/api/auth/{path}", json=dict(access_token="x" * 40, password="x")).status_code == 404
    assert client.get("/api/auth/options").json() ["email_enabled"] is False
