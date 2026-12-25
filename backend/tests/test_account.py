"""Email links, password change, data export and account deletion."""

import json

import psycopg
import pytest

from conftest import PASSWORD, TEST_URL, register

NEW = "Another-Horse-10"


def sql(query, *args):
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        cur = conn.execute(query, args)
        return cur.fetchall() if cur.description else None


def forgot(client, email="patient@example.com", language="en"):
    return client.post("/api/auth/forgot-password", json=dict(email=email, language=language))


def reset(client, token, password=NEW):
    return client.post("/api/auth/reset-password", json=dict(token=token, password=password))


def login(client, password, email="patient@example.com"):
    return client.post("/api/auth/login", json=dict(email=email, password=password)).status_code


def test_email_features_say_unavailable_without_smtp(patient):
    assert forgot(patient).status_code == 503
    assert patient.post("/api/auth/resend-verification", json={}).status_code == 503


def test_reset_password_end_to_end(patient, new_client, mailbox):
    assert forgot(new_client(), language="bn").status_code == 200
    to, purpose, token, language = mailbox[0]
    assert (to, purpose, language) == ("patient@example.com", "reset_password", "bn")
    visitor = new_client()
    assert reset(visitor, token).status_code == 200
    assert patient.get("/api/auth/me").status_code == 401  # every old session ended
    assert login(visitor, PASSWORD) == 401 and login(visitor, NEW) == 200
    assert visitor.get("/api/auth/me").json()["email_verified"] is True
    assert reset(visitor, token, "Third-Horse-11").status_code == 400  # single use


def test_unknown_email_looks_the_same(patient, new_client, mailbox):
    known, unknown = forgot(new_client()), forgot(new_client(), "nobody@example.com")
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(mailbox) == 1


def test_links_expire_and_are_replaced(patient, new_client, mailbox):
    client = new_client()
    forgot(client), forgot(client)
    old, new = mailbox[0][2], mailbox[1][2]
    assert reset(client, old).status_code == 400
    sql("UPDATE auth_tokens SET expires_at = (now() AT TIME ZONE 'UTC') - interval '1 minute'")
    assert reset(client, new).status_code == 400


def test_link_works_only_for_its_purpose_and_is_stored_hashed(new_client, mailbox):
    client = new_client()
    register(client)
    token = mailbox[0][2]
    assert mailbox[0][1] == "verify_email"
    assert reset(client, token).status_code == 400
    assert token not in str(sql("SELECT * FROM auth_tokens"))
    assert client.post("/api/auth/verify-email", json=dict(token=token)).status_code == 200
    assert client.get("/api/auth/me").json()["email_verified"] is True


def test_reset_mail_is_limited(patient, new_client, mailbox):
    client = new_client()
    assert [forgot(client).status_code for _ in range(4)] == [200, 200, 200, 429]


def test_change_password(patient, new_client):
    other = new_client()
    assert login(other, PASSWORD) == 200
    body = dict(current_password="wrong-one", new_password=NEW)
    assert patient.post("/api/auth/change-password", json=body).status_code == 403
    body["current_password"] = PASSWORD
    assert patient.post("/api/auth/change-password", json=body).status_code == 200
    assert patient.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert login(other, NEW) == 200


def blood(client):
    return client.post(
        "/api/blood-requests",
        json=dict(blood_group="O+", units_needed=1, hospital="Test", division="Dhaka", district="Dhaka"),
    )


def test_export_has_only_own_data_and_no_secrets(new_client):
    a, b = new_client(), new_client()
    register(a, "a@example.com"), register(b, "b@example.com")
    for c, word in ((a, "cardiologist"), (b, "gynecologist")):
        blood(c), c.post("/api/chat", json=dict(message=f"Find a {word}"))
    text = a.get("/api/account/export").text
    data = json.loads(text)
    assert data["account"]["email"] == "a@example.com"
    assert len(data["chat_history"]) == 2 and len(data["blood_requests"]) == 1
    assert "gynecologist" not in text and "b@example.com" not in text
    assert "password" not in text and "token" not in text


def test_delete_account_removes_only_that_patient(new_client, mailbox):
    a, b = new_client(), new_client()
    register(a, "a@example.com"), register(b, "b@example.com")
    for c in (a, b):
        blood(c), c.post("/api/chat", json=dict(message="Find a cardiologist"))
    assert a.post("/api/account/delete", json=dict(password="nope")).status_code == 403
    assert a.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    assert a.get("/api/auth/me").status_code == 401
    for table, column in (("chat_history", "patient_id"), ("blood_requests", "patient_id"),
                          ("patient_profiles", "user_id"), ("auth_tokens", "user_id"), ("users", "id")):
        assert {r[0] for r in sql(f"SELECT {column} FROM {table}")} == {2}, table


@pytest.mark.parametrize("path,body", [
    ("/api/auth/change-password", dict(current_password="x", new_password=NEW)),
    ("/api/account/delete", dict(password="x")),
    ("/api/auth/resend-verification", {}),
])
def test_account_actions_need_sign_in_and_own_site(client, patient, new_client, path, body):
    assert new_client().post(path, json=body).status_code == 401
    assert patient.post(path, json=body, headers={"Origin": "https://evil.example"}).status_code == 403


def test_clear_chat_history(new_client):
    a, b = new_client(), new_client()
    register(a, "a@example.com"), register(b, "b@example.com")
    for c in (a, b):
        c.post("/api/chat", json=dict(message="Find a cardiologist"))
    assert a.delete("/api/chat/history").status_code == 200
    assert a.get("/api/chat/history").json() == [] and len(b.get("/api/chat/history").json()) == 2


def test_email_text_and_failure(monkeypatch):
    from app import mailer
    from app.config import settings

    settings.SMTP_FROM = "Medinexa <no-reply@example.com>"
    sent = []

    class Server:
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None
        send_message = lambda self, m: sent.append(m)

    monkeypatch.setattr(mailer, "connect", Server)
    assert mailer.send_link_email("a@example.com", "reset_password", "https://x/#token=T", "bn")
    assert "https://x/#token=T" in sent[0].get_content() and "পাসওয়ার্ড" in sent[0].get_content()
    monkeypatch.setattr(mailer, "connect", lambda: (_ for _ in ()).throw(OSError("host secret")))
    assert mailer.send_link_email("a@example.com", "verify_email", "https://x") is False
