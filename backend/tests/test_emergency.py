"""Ambulance directory, emergency contacts, reminders, notifications, and safer picture answers."""

from datetime import timedelta

import psycopg
import pytest

from test_admin import admin, log, sql  # noqa: F401
from test_appointments import act, at, clinic, confirmed, news, people, second  # noqa: F401
from test_doctors import applicant, doctor, make_applicant  # noqa: F401

from app import booking, emergency
from app.ai_service import cautious
from app.database import SessionLocal
from app.safety import wants_ambulance

GOOD = dict(name="Test Provider", phone="01711000001", service_area="Narayanganj city", division="Dhaka", district="Narayanganj",
            area="Chashara", address="Test Road", latitude=23.62, longitude=90.50)


def add(admin, **changes):  # noqa: F811
    return admin.post("/api/admin/ambulances", json=GOOD | changes)


def check(admin, p, how="called", **changes):  # noqa: F811
    return admin.post(f"/api/admin/ambulances/{p['id']}/verify", json=dict(version=p["version"], how=how, confirmed=True) | changes)


def find(client, **query):
    r = client.post("/api/ambulances/search", json=query)
    assert r.status_code == 200, r.text
    return r.json()


# --- Ambulances ---
def test_nothing_is_invented(new_client):
    visitor = new_client()
    assert find(visitor) == {"items": [], "listed_total": 0, "demo": []}
    assert "Dhaka" in visitor.get("/api/ambulances/places").json()


def test_only_checked_providers_are_public(admin, new_client):  # noqa: F811
    visitor = new_client()
    p = add(admin).json()
    assert p["state"] == "unchecked" and p["phone"] == "+8801711000001" and find(visitor)["items"] == []
    assert check(admin, p, confirmed=False).status_code == 422 and check(admin, p, how="guessed").status_code == 422
    p = check(admin, p).json()
    item, = find(visitor)["items"]
    assert (item["state"], item["verified_how"], item["phone"]) == ("verified", "called", "+8801711000001") and item["verified_at"]
    # A changed number is not the number that was checked.
    p = admin.put(f"/api/admin/ambulances/{p['id']}", json=GOOD | dict(phone="01711000002", version=p["version"])).json()
    assert p["state"] == "unchecked" and find(visitor)["items"] == []
    check(admin, p)
    p = admin.get("/api/admin/ambulances").json()["items"][0]
    assert admin.post(f"/api/admin/ambulances/{p['id']}/unverify", json={"version": p["version"]}).status_code == 200
    assert find(visitor)["items"] == []
    assert admin.delete(f"/api/admin/ambulances/{p['id']}").status_code == 200
    assert [a[0] for a in log() if a[0].startswith("ambulance")] == [
        "ambulance.added", "ambulance.verified", "ambulance.changed", "ambulance.verified", "ambulance.unverified", "ambulance.removed"]
    assert "1711" not in str(log()) and "Test Provider" not in str(log())


def test_old_checks_run_out(admin, new_client):  # noqa: F811
    check(admin, add(admin).json())
    for age, state, shown in ((89, "verified", 1), (91, "due", 1), (181, "outdated", 0)):
        sql(f"UPDATE ambulance_providers SET verified_at = now() - interval '{age} days'")
        assert len(find(new_client())["items"]) == shown
        assert admin.get("/api/admin/ambulances").json()["items"][0]["state"] == state
        assert admin.get(f"/api/admin/ambulances?state={state}").json()["total"] == 1


def test_search_by_place_and_distance(admin, new_client):  # noqa: F811
    check(admin, add(admin).json())
    check(admin, add(admin, name="Far Provider", phone="01711000003", division="Chattogram", district="Chattogram", area=None,
                     latitude=22.35, longitude=91.80).json())
    check(admin, add(admin, name="No Map", phone="01711000004", latitude=None, longitude=None).json())
    visitor = new_client()
    names = lambda **q: [i["name"] for i in find(visitor, **q)["items"]]  # noqa: E731
    assert names(district="Chattogram") == ["Far Provider"] and names(area="chash") == ["No Map", "Test Provider"]
    assert names(area="%") == [] and names(division="Nowhere") == []
    near = find(visitor, latitude=23.62, longitude=90.41)["items"]
    assert [i["name"] for i in near] == ["Test Provider"] and 8 < near[0]["distance_km"] < 11
    assert visitor.post("/api/ambulances/search", json={"latitude": 23.6}).status_code == 422
    assert visitor.post("/api/ambulances/search", json={"latitude": 200, "longitude": 1}).status_code == 422


def test_examples_are_empty_and_apart(admin, new_client):  # noqa: F811
    visitor = new_client()
    assert admin.put("/api/admin/ambulances/demo/on").status_code == 200 and admin.put("/api/admin/ambulances/demo/on").status_code == 200
    found = find(visitor)
    assert found["items"] == [] and found["listed_total"] == 0 and len(found["demo"]) == 3
    for item in found["demo"]:
        assert item["state"] == "demo" and item["name"].startswith("DEMO") and item["phone"] is None and item["verified_at"] is None
    demo = admin.get("/api/admin/ambulances?state=demo").json()["items"][0]
    assert check(admin, demo).status_code == 409
    assert admin.put(f"/api/admin/ambulances/{demo['id']}", json=GOOD | dict(version=1)).status_code == 409
    for change in ("phone = '01711000009'", "verified_at = now(), verified_how = 'called'", "latitude = 23, longitude = 90", "address = 'x'"):
        with pytest.raises(psycopg.errors.CheckViolation):
            sql(f"UPDATE ambulance_providers SET {change}")
    admin.put("/api/admin/ambulances/demo/off")
    assert find(visitor)["demo"] == []


@pytest.mark.parametrize("change", [
    dict(phone="123"), dict(phone="javascript:1"), dict(phone=""), dict(name="  "), dict(service_area=""), dict(district="Atlantis"),
    dict(division="Khulna"), dict(latitude=None), dict(latitude=51.5, longitude=0.1), dict(name="x" * 200)])
def test_wrong_details_are_refused(admin, change):  # noqa: F811
    assert add(admin, **change).status_code == 422


@pytest.mark.parametrize("phone,kept", [("+880 1711-000001", "+8801711000001"), ("02-55165001", "0255165001"), ("10678", "10678"), ("09612345678", "09612345678")])
def test_real_kinds_of_numbers(admin, phone, kept):  # noqa: F811
    assert add(admin, phone=phone).json()["phone"] == kept


def test_same_number_twice_and_old_screens(admin):  # noqa: F811
    p = add(admin).json()
    assert add(admin).status_code == 409
    check(admin, p)
    assert check(admin, p).status_code == 409  # the screen was old
    assert admin.put(f"/api/admin/ambulances/{p['id']}", json=GOOD | dict(version=p["version"])).status_code == 409


def test_only_admins_manage(admin, clinic, people, new_client):  # noqa: F811
    p = add(admin).json()
    for client, code in ((people(), 403), (clinic, 403), (new_client(), 401)):
        assert client.get("/api/admin/ambulances").status_code == code and add(client).status_code == code
        assert check(client, p).status_code == code and client.delete(f"/api/admin/ambulances/{p['id']}").status_code == code
        assert client.put("/api/admin/ambulances/demo/on").status_code == code


# --- Emergency contacts ---
def test_contacts_are_private_and_few(people, admin):  # noqa: F811
    a, b = people("a"), people("b")
    put = lambda c, n, name="Karim": c.post("/api/emergency-contacts", json=dict(name=name, phone=f"0171100000{n}"))  # noqa: E731
    assert put(a, 1).status_code == 201 and put(a, 1).status_code == 409
    assert put(a, 2).status_code == 201 and put(a, 3).status_code == 201 and put(a, 4).status_code == 409
    assert put(b, 1, " ").status_code == 422 and b.post("/api/emergency-contacts", json=dict(name="Xy", phone="999")).status_code == 422
    first = a.get("/api/emergency-contacts").json()["items"][0]
    assert b.get("/api/emergency-contacts").json()["items"] == [] and b.delete(f"/api/emergency-contacts/{first['id']}").status_code == 404
    assert "Karim" in a.get("/api/account/export").text and "Karim" not in admin.get("/api/admin/audit").text
    assert len(a.delete(f"/api/emergency-contacts/{first['id']}").json()["items"]) == 2
    a.post("/api/account/delete", json={"password": "Correct-Horse-9"})
    assert sql("SELECT count(*) FROM emergency_contacts") == [(0,)]


# --- Reminders and notifications ---
def remind():
    with SessionLocal() as db:
        return booking.remind(db)


def test_one_reminder_for_each_agreed_time(clinic, people):  # noqa: F811
    person = people()
    visit = confirmed(clinic, person, at(3))
    remind()
    assert "appointment_reminder" not in news(person)
    sql("UPDATE appointments SET starts_at = now() + interval '20 hours', ends_at = now() + interval '21 hours', updated_at = now() - interval '2 days'")
    remind(), remind()
    assert news(person).count("appointment_reminder") == 1 and news(clinic).count("appointment_reminder") == 1
    # A new time is a new reminder.
    now = person.get("/api/appointments").json()["upcoming"][0]
    assert act(person, now, "reschedule", starts_at=at(5).isoformat()).status_code == 200
    assert sql("SELECT reminded_at FROM appointments") == [(None,)]
    assert visit


@pytest.mark.parametrize("change", ["status = 'requested'", "status = 'cancelled'", "starts_at = now() + interval '1 hour', ends_at = now() + interval '2 hours'",
                                    "updated_at = now()"])
def test_no_misleading_reminder(clinic, people, change):  # noqa: F811
    person = people()
    confirmed(clinic, person, at(3))
    sql("UPDATE appointments SET starts_at = now() + interval '20 hours', ends_at = now() + interval '21 hours', updated_at = now() - interval '2 days'")
    sql(f"UPDATE appointments SET {change}")
    remind()
    assert "appointment_reminder" not in news(person)


def test_notifications_one_by_one_and_older(people):  # noqa: F811
    a, b = people("a"), people("b")
    for user, count in ((a.id, 120), (b.id, 1)):
        sql(f"INSERT INTO notifications (user_id, kind) SELECT {user}, 'doctor_applied' FROM generate_series(1, {count})")
    page = a.get("/api/notifications").json()
    assert page["unread"] == 120 and len(page["items"]) == 50
    seen = [i["id"] for i in page["items"]]
    while page["next_before"]:
        page = a.get(f"/api/notifications?before={page['next_before']}").json()
        seen += [i["id"] for i in page["items"]]
    assert len(set(seen)) == 120
    theirs = b.get("/api/notifications").json()["items"][0]["id"]
    assert a.post("/api/notifications/read", json={"ids": [seen[0], theirs]}).status_code == 200
    assert a.get("/api/notifications").json()["unread"] == 119 and b.get("/api/notifications").json()["unread"] == 1
    assert a.post("/api/notifications/read", json={"ids": []}).status_code == 422
    a.post("/api/notifications/read")
    assert a.get("/api/notifications").json()["unread"] == 0 and b.get("/api/notifications").json()["unread"] == 1


# --- Chat and pictures ---
@pytest.mark.parametrize("text", ["I need an ambulance", "Ambulance number Dhaka", "অ্যাম্বুলেন্স লাগবে", "এম্বুলেন্স নাম্বার"])
def test_chat_sends_to_999_first(patient, text):
    assert wants_ambulance(text)
    answer = patient.post("/api/chat", json=dict(message=text, language="bn" if text[0] > "z" else "en")).json()
    said = answer["assistant_message"]["message"]
    assert "999" in said or "৯৯৯" in said
    assert answer["suggested_route"] == "/dashboard/ambulance" or answer["emergency_notice"]


@pytest.mark.parametrize("text,kept", [
    ("The skin looks red. Take 500 mg paracetamol.", "The skin looks red."),
    ("It may be a rash. You definitely have eczema.", "It may be a rash."),
    ("This is not a confirmed diagnosis.", "This is not a confirmed diagnosis."),
    ("Use it twice a day. See a doctor.", "See a doctor."),
    ("লালচে ভাব দেখা যাচ্ছে। ৫০০ মিলিগ্রাম খান।", "লালচে ভাব দেখা যাচ্ছে।"),
    ("নিশ্চিতভাবে বলা যায় না।", "নিশ্চিতভাবে বলা যায় না।"), ("এটি নিশ্চিতভাবে একজিমা।", ""), ("দিনে ২ বার লাগান।", ""),
])
def test_picture_answers_hold_no_dose_and_no_certainty(text, kept):
    assert cautious(text) == kept


def test_a_picture_of_something_else_is_not_reviewed(patient, monkeypatch):
    import json
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app import ai_service
    from app.config import settings
    from test_photo_privacy import photo

    settings.GROQ_API_KEY, settings.GROQ_VISION_MODEL = "unit-test-key", "qwen/qwen3.8-27b"
    answer = {"is_medical_photo": False, "summary": "A cat."}
    call = AsyncMock(side_effect=lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(answer)))]))
    monkeypatch.setattr(ai_service, "AsyncGroq", lambda **_: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=call))))
    send = lambda: patient.post("/api/image-analysis", files={"file": ("a.jpg", photo(), "image/jpeg")}, data={"consent": "true", "language": "en"})  # noqa: E731
    r = send()
    assert r.status_code == 422 and "does not look like" in r.json()["detail"]
    answer.update(is_medical_photo=True, summary="Red skin. Take 500 mg paracetamol.", possible_explanations=["You definitely have eczema.", "Perhaps a rash."],
                  first_aid_guidance=["Take 2 tablets.", "Keep it clean."])
    r = send()
    assert r.status_code == 200, r.text
    r = r.json()
    assert r["summary"] == "Red skin." and r["possible_explanations"] == ["Perhaps a rash."] and r["first_aid_guidance"] == ["Keep it clean."]


def test_limits_are_sensible():
    assert emergency.CHECK_DUE < emergency.CHECK_LOST and booking.REMIND_LATEST > timedelta(hours=2)
