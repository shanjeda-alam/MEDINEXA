"""Roles, admin panel API, audit log and directory controls."""

import re

import jwt
import psycopg
import pytest

from conftest import PASSWORD, TEST_URL, register

ROOT = "admin@example.com"


def sql(query, *args):
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        cur = conn.execute(query, args)
        return cur.fetchall() if cur.description else None


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json=dict(email=email, password=password))


@pytest.fixture
def admin(new_client):
    client = new_client()
    register(client, ROOT, name="Root Admin")
    sql("UPDATE users SET role = 'admin', email_verified_at = now(), token_version = 5 WHERE email = %s", ROOT)
    assert login(client, ROOT).status_code == 200
    return client


@pytest.fixture
def person(new_client):
    client = new_client()
    client.id = register(client, "rahim@example.com", name="Rahim Uddin").json()["user"]["id"]
    return client


def log(action=None):
    return [r for r in sql("SELECT action, actor_id, actor_role, target_id, details::text, ip FROM audit_logs ORDER BY id")
            if action in (None, r[0])]


def admin_routes():
    from app.main import app

    found = []
    for path, methods in app.openapi()["paths"].items():
        if path.startswith("/api/admin"):
            found += [(m.upper(), re.sub(r"\{\w+\}", "1", path.replace("{kind}", "identity"))) for m in methods]
    return found


# --- who gets in ---
def test_every_admin_route_refuses_everyone_else(admin, person, new_client):
    routes = admin_routes()
    assert len(routes) >= 19
    sql("INSERT INTO users (full_name, email, password_hash) SELECT 'D', 'doc@example.com', password_hash FROM users LIMIT 1")
    sql("UPDATE users SET role = 'doctor' WHERE email = 'doc@example.com'")
    doctor, stranger = new_client(), new_client()
    assert login(doctor, "doc@example.com").status_code == 200
    for method, path in routes:
        assert stranger.request(method, path, json={}).status_code == 401, path
        assert person.request(method, path, json={}).status_code == 403, path
        assert doctor.request(method, path, json={}).status_code == 403, path


def test_admin_changes_need_own_site(admin, person):
    evil = {"Origin": "https://evil.example"}
    for method, path in admin_routes():
        if method != "GET":
            body = dict(reason="a good reason", role="patient", password=PASSWORD, visible=True, version=1,
                        checked_bmdc=True, checked_identity=True, checked_qualifications=True, checked_changes=True)
            assert admin.request(method, path, json=body, headers=evil).status_code == 403, path


def test_nobody_can_choose_their_own_role(new_client, person):
    client = new_client()
    body = dict(full_name="Sly One", email="sly@example.com", password=PASSWORD, confirm_password=PASSWORD,
                role="admin", suspended_at=None)
    assert client.post("/api/auth/register", json=body).json()["user"]["role"] == "patient"
    person.put("/api/auth/profile", json=dict(area="Mirpur", role="admin"))
    assert person.get("/api/auth/me").json()["role"] == "patient"


def test_losing_the_role_works_at_once(admin):
    assert admin.get("/api/admin/overview").status_code == 200
    sql("UPDATE users SET role = 'patient' WHERE email = %s", ROOT)
    assert admin.get("/api/admin/overview").status_code == 403


def test_admin_session_is_short(new_client, admin, person):
    def age(response):
        return int(re.search(r"Max-Age=(\d+)", response.headers["set-cookie"])[1])

    for client, email in ((new_client(), ROOT), (new_client(), "rahim@example.com")):
        response = client.post("/api/auth/login", json=dict(email=email, password=PASSWORD, remember_me=True))
        claims = jwt.decode(client.cookies.get("medinexa_session"), options={"verify_signature": False})
        assert claims["exp"] - claims["iat"] == age(response) == (8 * 3600 if email == ROOT else 7 * 86400)
    assert len(log("admin.signed_in")) == 2


# --- privacy ---
def test_admin_never_sees_health_data(admin, person):
    person.put("/api/auth/profile", json=dict(blood_group="AB-", area="SecretArea", date_of_birth="1990-02-03"))
    person.post("/api/chat", json=dict(message="Find a cardiologist for my SecretIllness"))
    person.post("/api/blood-requests", json=dict(blood_group="AB-", units_needed=1, hospital="SecretHospital",
                                                 division="Dhaka", district="Dhaka"))
    pages = [admin.get(path).text for path in ("/api/admin/overview", "/api/admin/users", f"/api/admin/users/{person.id}",
                                               "/api/admin/listings", "/api/admin/audit")]
    for word in ("Secret", "AB-", "1990", "password", "token"):
        assert word not in "".join(pages), word
    # An admin account is an ordinary account on patient routes: it sees only its own data.
    assert admin.get("/api/chat/history").json() == [] and admin.get("/api/blood-requests").json() == []


def test_email_is_masked_until_opened_and_opening_is_logged(admin, person):
    assert "rahim@example.com" not in admin.get("/api/admin/users").text
    assert admin.get(f"/api/admin/users/{person.id}").json()["email"] == "rahim@example.com"
    assert [r[3] for r in log("user.viewed")] == [str(person.id)]


# --- accounts ---
def test_search_and_filters(admin, person):
    find = lambda **q: [u["full_name"] for u in admin.get("/api/admin/users", params=q).json()["items"]]
    assert find(q="rahim@ex") == ["Rahim Uddin"] == find(q="UDDIN") == find(role="patient")
    assert find(q="%") == [] == find(q="_") == find(state="suspended")
    assert find(role="admin") == ["Root Admin"]


def test_suspend_and_reactivate(admin, person, new_client):
    url = f"/api/admin/users/{person.id}"
    assert admin.post(f"{url}/suspend", json=dict(reason=" x ")).status_code == 422
    assert admin.post(f"{url}/suspend", json=dict(reason="Sent abusive messages")).json()["suspended"] is True
    assert person.get("/api/auth/me").status_code == 401
    visitor = new_client()
    assert login(visitor, "rahim@example.com", "wrong-password").status_code == 401
    assert login(visitor, "rahim@example.com").status_code == 403
    assert "abusive" not in str(log())
    assert admin.post(f"{url}/reactivate").json()["suspended_reason"] is None
    assert login(visitor, "rahim@example.com").status_code == 200
    assert [r[0] for r in log()][-2:] == ["user.suspended", "user.reactivated"]


def test_end_sessions(admin, person):
    assert admin.post(f"/api/admin/users/{person.id}/end-sessions").status_code == 200
    assert person.get("/api/auth/me").status_code == 401 and login(person, "rahim@example.com").status_code == 200


def test_role_change_rules(admin, person):
    url = f"/api/admin/users/{person.id}/role"
    change = lambda role, password=PASSWORD, to=url: admin.post(to, json=dict(role=role, password=password)).status_code
    assert change("admin", "wrong-password") == 403
    assert change("doctor") == 422  # only verification will create doctors
    assert change("admin") == 409  # email not confirmed
    sql("UPDATE users SET email_verified_at = now() WHERE id = %s", person.id)
    assert change("admin") == 200
    assert person.get("/api/auth/me").status_code == 401  # must sign in again
    assert login(person, "rahim@example.com").status_code == 200 and person.get("/api/admin/overview").status_code == 200
    assert admin.post(f"/api/admin/users/{person.id}/suspend", json=dict(reason="some reason")).status_code == 409
    assert change("patient") == 200
    assert [r[4] for r in log("user.role_changed")] == ['{"after": "admin", "before": "patient"}',
                                                        '{"after": "patient", "before": "admin"}']


def test_admin_cannot_lock_themselves_out(admin):
    me = admin.get("/api/auth/me").json()["id"]
    for path, body in (("suspend", dict(reason="some reason")), ("end-sessions", {}), ("reactivate", {}),
                       ("role", dict(role="patient", password=PASSWORD))):
        assert admin.post(f"/api/admin/users/{me}/{path}", json=body).status_code == 409
    assert admin.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 409


def test_role_password_guessing_is_limited(admin, person):
    codes = [admin.post(f"/api/admin/users/{person.id}/role", json=dict(role="admin", password=f"no{i}")).status_code
             for i in range(6)]
    assert codes == [403] * 5 + [429]


# --- audit log ---
@pytest.mark.parametrize("statement", ["UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"])
def test_log_cannot_be_changed(admin, statement):
    with pytest.raises(psycopg.errors.RaiseException):
        sql(statement)
    assert log("admin.signed_in")


def test_account_events_are_logged_without_personal_details(new_client):
    client = new_client()
    register(client)
    client.post("/api/auth/change-password", json=dict(current_password=PASSWORD, new_password="Another-Horse-10"))
    client.post("/api/account/delete", json=dict(password="Another-Horse-10"))
    assert [r[0] for r in log()] == ["account.password_changed", "account.deleted"]
    assert "patient@example.com" not in str(log()) and all(r[5] is None for r in log())


def test_log_filters_and_pages(admin, person):
    for _ in range(25):
        admin.get(f"/api/admin/users/{person.id}")
    first = admin.get("/api/admin/audit").json()
    rest = admin.get("/api/admin/audit", params=dict(before=first["next_before"])).json()
    ids = [r["id"] for r in first["items"] + rest["items"]]
    assert len(ids) == 26 == len(set(ids)) and rest["next_before"] is None
    assert len(admin.get("/api/admin/audit", params=dict(action="admin.signed_in")).json()["items"]) == 1


# --- overview ---
def test_overview_counts(admin, person):
    person.post("/api/chat", json=dict(message="Find a cardiologist"))
    data = admin.get("/api/admin/overview").json()
    assert data["counts"] == dict(accounts=2, admins=1, confirmed_emails=1, suspended=0, chat_users_7d=1, deleted_30d=0,
                                  doctors_waiting=0, doctors_verified=0, visits_coming=0, blood_open=0, reports_open=0)
    assert len(data["daily"]) == 30
    assert sum(d["new_accounts"] for d in data["daily"]) == 2 and data["daily"][-1]["chat_questions"] == 1


def test_days_use_bangladesh_time(admin):
    # 20:00 UTC is already the next day in Bangladesh.
    sql("UPDATE users SET created_at = ((date_trunc('day', now() AT TIME ZONE 'UTC') - interval '4 hours') AT TIME ZONE 'UTC')")
    (day,), = sql("SELECT ((date_trunc('day', now() AT TIME ZONE 'UTC') + interval '2 hours'))::date::text")
    daily = {d["day"]: d["new_accounts"] for d in admin.get("/api/admin/overview").json()["daily"]}
    assert daily[day] == 1


# --- directory ---
def test_hidden_doctor_disappears_everywhere(admin, person):
    doctor = person.get("/api/doctors", params=dict(specialization="cardiologist")).json()["items"][0]
    url = f"/api/admin/listings/{doctor['external_key']}"
    total = person.get("/api/doctors").json()["total"]
    assert admin.post(f"{url}/hide", json=dict(reason="Doctor asked us to remove it")).json()["hidden"] == 1
    assert person.get("/api/doctors").json()["total"] == total - 1
    assert person.get(f"/api/doctors/{doctor['id']}").status_code == 404
    everything = person.get("/api/dhaka-directory", params=dict(doctor_page_size=100)).text + person.get(
        "/api/doctors/search", params=dict(q=doctor["name"])).text
    assert doctor["external_key"] not in everything
    reply = person.post("/api/chat", json=dict(message="Find a cardiologist")).json()["assistant_message"]["message"]
    assert doctor["name"] not in reply
    # Other links keep working, because ids do not move.
    other = person.get("/api/doctors").json()["items"][-1]
    assert person.get(f"/api/doctors/{other['id']}").json()["name"] == other["name"]
    assert admin.get("/api/admin/listings", params=dict(state="hidden")).json()["items"][0]["reason"]
    assert admin.post(f"{url}/restore").json()["hidden"] == 0
    assert person.get("/api/doctors").json()["total"] == total


def test_all_listings_can_be_switched_off(admin, person, new_client):
    assert admin.put("/api/admin/listings/visibility", json=dict(visible=False)).json()["visible"] is False
    restarted = new_client()  # a new start reads the setting again
    register(restarted, "late@example.com")
    for client in (person, restarted):
        assert client.get("/api/doctors").json()["total"] == 0
        directory = client.get("/api/dhaka-directory").json()
        assert directory["total_doctors"] == 0 and directory["total_hospitals"] > 0
        assert all(h["doctor_count"] == 0 for h in directory["hospitals"])
    admin.put("/api/admin/listings/visibility", json=dict(visible=True))
    assert person.get("/api/doctors").json()["total"] > 0
    assert [r[0] for r in log()][-2:] == ["listings.hidden", "listings.shown"]


def test_unknown_listing(admin):
    assert admin.post("/api/admin/listings/nope/hide", json=dict(reason="some reason")).status_code == 404


# --- first admin, from the server ---
def test_command_line_tool(person, monkeypatch, capsys):
    import manage_admin

    typed = iter(["wrong@example.com", "rahim@example.com"])
    monkeypatch.setattr("builtins.input", lambda _: next(typed))
    assert manage_admin.main(["grant", "nobody@example.com"]) == 1
    assert manage_admin.main(["grant", "rahim@example.com"]) == 1  # email not confirmed
    sql("UPDATE users SET email_verified_at = now()")
    assert manage_admin.main(["grant", "rahim@example.com"]) == 1  # typed wrongly
    assert manage_admin.main(["grant", "rahim@example.com"]) == 0
    assert sql("SELECT role FROM users") == [("admin",)]
    assert [(r[1], r[2], r[3]) for r in log("user.role_changed")] == [(None, "server", str(person.id))]
    assert manage_admin.main(["list"]) == 0 and "rahim@example.com" in capsys.readouterr().out
