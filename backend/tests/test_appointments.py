"""Appointments: booking, answers, moving, cancelling, privacy, races, time, admins, database rules."""

import re
import threading
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import psycopg
import pytest

from conftest import PASSWORD, TEST_URL, register
from test_admin import admin, log, login, sql  # noqa: F401
from test_doctors import approve, confirm_email, doctor, applicant, make_applicant  # noqa: F401

from app import booking
from app.rate_limit import limiter

DHAKA = timezone(timedelta(hours=6))
REASON = {"reason": "Not available that day"}
ALL_WEEK = [dict(weekday=d, start_time="10:00", end_time="12:00", slot_minutes=20) for d in range(7)]


def day(n):
    return datetime.now(DHAKA).date() + timedelta(days=n)


def at(n, clock="10:00"):
    return datetime.fromisoformat(f"{day(n)}T{clock}:00+06:00")


def open_booking(admin, value=True):  # noqa: F811
    assert admin.put("/api/admin/appointments/booking", json={"open": value}).status_code == 200


def show(client, hours=ALL_WEEK):
    assert client.put("/api/doctor/schedule", json={"hours": hours}).status_code == 200
    r = client.put("/api/doctor/booking", json={"accepting": True, "consent": True})
    assert r.status_code == 200, r.text


@pytest.fixture
def clinic(admin, doctor):  # noqa: F811
    """A verified doctor who takes bookings, on a site where booking is open."""
    open_booking(admin)
    show(doctor)
    return doctor


@pytest.fixture
def people(new_client):
    def make(name="rahima"):
        client = new_client()
        client.email = f"{name}@example.com"
        limiter.clear("register:testclient")
        client.id = register(client, client.email, name=f"{name.title()} Account").json()["user"]["id"]
        confirm_email(client.id)
        return client

    return make


@pytest.fixture
def second(admin, make_applicant):  # noqa: F811
    other = make_applicant("second", bmdc_number="4", full_name="Dr. Second Doctor")
    assert approve(admin, other).status_code == 200 and login(other, other.email).status_code == 200
    return other


def book(client, doctor_id, when=None, **changes):
    return client.post("/api/appointments", json=dict(
        doctor_id=doctor_id, starts_at=(when or at(3)).isoformat(), shared_name="Rahima Begum",
        contact_phone="01712345678", note="Chest pain when climbing stairs", consent=True) | changes)


def booked(client, doctor_id, when=None):
    r = book(client, doctor_id, when)
    assert r.status_code == 201, r.text
    return r.json()


def act(client, visit, what, side="", **body):
    return client.post(f"/api/{side}appointments/{visit['id']}/{what}", json={"version": visit["version"], **body})


def news(client):
    return [n["kind"] for n in client.get("/api/notifications").json()["items"]]


def confirmed(clinic, person, when=None):
    visit = booked(person, clinic.id, when)
    visit["version"] = act(clinic, visit, "accept", "doctor/").json()["version"]
    return visit


# --- Closed until people open it ---
def test_nothing_is_public_by_default(admin, doctor, people):  # noqa: F811
    person = people()
    assert person.get("/api/auth/options").json()["booking"] is False
    assert person.get("/api/booking/doctors").json()["items"] == []
    open_booking(admin)
    assert person.get("/api/auth/options").json()["booking"] is True
    # A verified doctor is still invisible until they agree themselves.
    assert person.get("/api/booking/doctors").json()["items"] == []
    assert person.get(f"/api/booking/doctors/{doctor.id}").status_code == 404
    assert book(person, doctor.id).status_code == 409


def test_doctor_must_agree_and_have_hours(doctor):  # noqa: F811
    turn = lambda **b: doctor.put("/api/doctor/booking", json=b)
    assert "agree" in turn(accepting=True).json()["detail"]
    assert "weekly hours" in turn(accepting=True, consent=True).json()["detail"]
    show(doctor)
    assert doctor.get("/api/doctor/overview").json()["profile"]["accepting_bookings"] is True
    assert turn(accepting=False).json() == {"accepting_bookings": False}


def test_admin_closing_stops_new_bookings_only(admin, clinic, people):  # noqa: F811
    person = people()
    visit = booked(person, clinic.id)
    open_booking(admin, False)
    assert person.get("/api/booking/doctors").json()["items"] == []
    assert book(people("other"), clinic.id, at(4)).status_code == 409
    assert act(person, visit, "reschedule", starts_at=at(4).isoformat()).status_code == 409
    assert act(clinic, visit, "accept", "doctor/").status_code == 200
    assert len(person.get("/api/appointments").json()["upcoming"]) == 1


# --- Finding a doctor ---
def test_public_profile_shows_exactly_what_was_agreed(clinic, people):
    item, = people().get("/api/booking/doctors").json()["items"]
    assert set(item) == {"id", "full_name", "specialization", "qualifications", "experience_years", "workplace",
                         "workplace_address", "bio", "bmdc_type", "bmdc_number", "fee"}
    text = people("x").get(f"/api/booking/doctors/{clinic.id}").text
    assert "1712345678" not in text and "applicant@example.com" not in text


def test_search_and_filter(clinic, second, people):
    show(second)
    person = people()
    find = lambda **q: [d["full_name"] for d in person.get("/api/booking/doctors", params=q).json()["items"]]
    assert find() == ["Dr. Second Doctor", "Dr. Test Applicant"]
    assert find(q="second") == ["Dr. Second Doctor"] and find(q="%") == []
    assert find(specialization="Cardiology") == find() and find(specialization="Neurology") == []
    assert person.get("/api/booking/doctors").json()["specializations"] == ["Cardiology"]


# --- Times, in Bangladesh ---
def test_slots_follow_bangladesh_time(clinic, people, monkeypatch):
    # Friday 1 January 2027, 1:30 am in Dhaka. In UTC it is still Thursday.
    monkeypatch.setattr(booking, "now", lambda: datetime(2026, 12, 31, 19, 30, tzinfo=timezone.utc))
    hours = [dict(weekday=5, start_time="00:00", end_time="04:00", slot_minutes=60),
             dict(weekday=4, start_time="23:00", end_time="23:50", slot_minutes=20)]
    assert clinic.put("/api/doctor/schedule", json={"hours": hours}).status_code == 200
    slots = [datetime.fromisoformat(s) for s in people().get(f"/api/booking/doctors/{clinic.id}").json()["slots"]]
    first = [s.astimezone(DHAKA) for s in slots][:6]
    # Two hours' notice from 1:30 am leaves nothing before 3:30 am, so Friday the 1st has no slot.
    assert [f"{s:%a %d %H:%M}" for s in first] == [
        "Thu 07 23:00", "Thu 07 23:20", "Fri 08 00:00", "Fri 08 01:00", "Fri 08 02:00", "Fri 08 03:00"]
    assert max(slots).astimezone(DHAKA).date() <= date(2027, 1, 31)


def test_the_same_moment_in_any_zone_is_one_slot(clinic, people):
    london = at(3).astimezone(timezone.utc)
    visit = booked(people(), clinic.id, london)
    assert datetime.fromisoformat(visit["starts_at"]) == at(3)
    assert book(people("other"), clinic.id, at(3)).status_code == 409
    assert book(people("third"), clinic.id, None, starts_at=f"{day(5)}T10:00:00").status_code == 422  # no zone given


@pytest.mark.parametrize("when", [lambda: at(3, "09:40"), lambda: at(3, "12:00"), lambda: at(3, "10:10"),
                                  lambda: at(3, "11:50"), lambda: at(40), lambda: at(-1), lambda: at(3) + timedelta(seconds=1)])
def test_only_offered_times_can_be_booked(clinic, people, when):
    assert book(people(), clinic.id, when()).status_code == 409


def test_two_hours_notice(clinic, people, monkeypatch):
    person = people()
    for minutes, code in ((119, 409), (121, 201)):
        monkeypatch.setattr(booking, "now", lambda m=minutes: at(3) - timedelta(minutes=m))
        assert book(person, clinic.id).status_code == code


def test_time_off_blocks_and_is_blocked(clinic, people):
    off = lambda a, b: clinic.post("/api/doctor/time-off", json=dict(start_date=str(day(a)), end_date=str(day(b))))
    assert off(3, 4).status_code == 201
    person = people()
    assert book(person, clinic.id).status_code == 409 and book(person, clinic.id, at(5)).status_code == 201
    assert off(5, 6).status_code == 409
    act(person, person.get("/api/appointments").json()["upcoming"][0], "cancel")
    assert off(5, 6).status_code == 201


def test_changed_hours_keep_visits_and_still_block_overlaps(clinic, people):
    booked(people(), clinic.id, at(3, "10:20"))
    hours = [{**h, "slot_minutes": 60} for h in ALL_WEEK]
    clinic.put("/api/doctor/schedule", json={"hours": hours})
    other = people("other")
    assert book(other, clinic.id, at(3, "10:00")).status_code == 409  # would run over the 10:20 visit
    assert book(other, clinic.id, at(3, "11:00")).status_code == 201


# --- Booking and answers ---
def test_whole_visit(clinic, people):
    person = people()
    visit = booked(person, clinic.id)
    assert visit["status"] == "requested" and news(clinic)[0] == "appointment_requested"
    listed = clinic.get("/api/doctor/appointments").json()
    assert listed["counts"] == dict(requests=1, upcoming=0)
    assert clinic.get("/api/doctor/overview").json()["requests"] == 1
    done = act(clinic, visit, "accept", "doctor/").json()
    assert done["status"] == "confirmed" and news(person) == ["appointment_accepted"]
    mine, = person.get("/api/appointments").json()["upcoming"]
    assert mine["status"] == "confirmed" and mine["workplace_address"] == "12 Test Road, Dhaka"
    assert [r[0] for r in log() if r[0].startswith("appointment")] == ["appointment.requested", "appointment.accepted"]


def test_decline_needs_a_reason_and_frees_the_time(clinic, people):
    person = people()
    visit = booked(person, clinic.id)
    assert act(clinic, visit, "decline", "doctor/").status_code == 422
    assert act(clinic, visit, "decline", "doctor/", **REASON).status_code == 200
    old, = person.get("/api/appointments").json()["previous"]
    assert (old["status"], old["reason"]) == ("declined", REASON["reason"]) and news(person) == ["appointment_declined"]
    assert act(clinic, dict(visit, version=2), "accept", "doctor/").status_code == 409
    assert book(people("other"), clinic.id).status_code == 201


def test_booking_needs_consent_a_name_and_a_confirmed_email(clinic, people, patient):
    person = people()
    for bad in (dict(consent=False), dict(shared_name=" "), dict(contact_phone="12345"), dict(note="<script>"),
                dict(note="x" * 501)):
        assert book(person, clinic.id, **bad).status_code == 422, bad
    assert "confirm your email" in book(patient, clinic.id).json()["detail"]
    assert book(person, clinic.id, contact_phone=None, note=None).status_code == 201


def test_limits(admin, clinic, make_applicant, people):  # noqa: F811
    person = people()
    booked(person, clinic.id)
    assert "already have an open appointment" in book(person, clinic.id, at(4)).json()["detail"]
    assert "yourself" in book(clinic, clinic.id).json()["detail"]
    for n in range(5):
        other = make_applicant(f"d{n}", bmdc_number=str(50 + n))
        approve(admin, other), login(other, other.email), show(other)
        if n == 0:
            assert "at this time" in book(person, other.id).json()["detail"]
        r = book(person, other.id, at(4 + n))
    assert r.status_code == 409 and "5 open" in r.json()["detail"]


def test_booking_is_rate_limited(clinic, people):
    person = people()
    codes = [book(person, clinic.id, at(3, "09:00")).status_code for _ in range(11)]
    assert codes == [409] * 10 + [429]


# --- Cancelling and moving ---
def test_patient_cancels(clinic, people, monkeypatch):
    person = people()
    visit = confirmed(clinic, person)
    assert act(person, visit, "cancel").json()["status"] == "cancelled"
    assert news(clinic)[0] == "appointment_cancelled"
    assert act(person, dict(visit, version=3), "cancel").status_code == 409
    late = confirmed(clinic, person, at(4))
    monkeypatch.setattr(booking, "now", lambda: at(4) - timedelta(minutes=90))
    assert "too late" in act(person, late, "cancel").json()["detail"]
    assert act(person, late, "reschedule", starts_at=at(5).isoformat()).status_code == 409
    assert act(clinic, late, "cancel", "doctor/", **REASON).status_code == 200


def test_unanswered_request_expires(clinic, people, monkeypatch):
    person = people()
    visit = booked(person, clinic.id)
    monkeypatch.setattr(booking, "now", lambda: at(3) + timedelta(minutes=1))
    assert act(clinic, visit, "accept", "doctor/").status_code == 409
    assert clinic.get("/api/doctor/appointments").json()["items"] == []
    old, = clinic.get("/api/doctor/appointments?view=previous").json()["items"]
    assert old["status"] == "expired" and old["patient_name"] is None and old["note"] is None
    monkeypatch.setattr(booking, "now", lambda: at(3) + timedelta(hours=1))
    assert person.get("/api/appointments").json()["previous"][0]["status"] == "expired"


def test_moving_is_one_step_and_asks_again(clinic, people):
    person, other = people(), people("other")
    visit = confirmed(clinic, person)
    blocked = booked(other, clinic.id, at(4))
    r = act(person, visit, "reschedule", starts_at=at(4).isoformat())
    assert r.status_code == 409  # taken, and the old time is still held
    assert person.get("/api/appointments").json()["upcoming"][0]["status"] == "confirmed"
    moved = act(person, visit, "reschedule", starts_at=at(5).isoformat()).json()
    assert moved["status"] == "requested" and datetime.fromisoformat(moved["starts_at"]) == at(5)
    assert news(clinic)[0] == "appointment_moved"
    assert act(other, blocked, "reschedule", starts_at=at(3).isoformat()).status_code == 200  # the old time is free
    # The doctor cannot accept the old version by mistake.
    assert act(clinic, visit, "accept", "doctor/").status_code == 409
    assert act(clinic, moved, "accept", "doctor/").status_code == 200


def test_moving_to_a_neighbour_that_overlaps_itself(clinic, people):
    person = people()
    visit = booked(person, clinic.id, at(3, "10:20"))
    clinic.put("/api/doctor/schedule", json={"hours": [{**h, "slot_minutes": 30} for h in ALL_WEEK]})
    seen = lambda q: at(3, "10:30") in [datetime.fromisoformat(s) for s in person.get(
        f"/api/booking/doctors/{clinic.id}{q}").json()["slots"]]
    assert not seen("") and seen(f"?moving={visit['id']}")
    assert act(person, visit, "reschedule", starts_at=at(3, "10:30").isoformat()).status_code == 200


def test_moving_has_a_limit(clinic, people):
    person = people()
    visit = booked(person, clinic.id)
    for n in range(3):
        visit = act(person, visit, "reschedule", starts_at=at(4 + n).isoformat()).json()
    assert visit["can_move"] is False
    assert act(person, visit, "reschedule", starts_at=at(9).isoformat()).status_code == 409


def test_complete_only_after_the_start(clinic, people, monkeypatch):
    person = people()
    visit = confirmed(clinic, person)
    assert act(clinic, visit, "complete", "doctor/").status_code == 409
    monkeypatch.setattr(booking, "now", lambda: at(3) + timedelta(minutes=5))
    assert act(clinic, visit, "complete", "doctor/").json()["status"] == "completed"
    assert act(clinic, dict(visit, version=3), "cancel", "doctor/", **REASON).status_code == 409


# --- Two people at once ---
def together(*jobs):
    codes, gate = [], threading.Barrier(len(jobs))

    def run(job):
        gate.wait()
        codes.append(job().status_code)

    threads = [threading.Thread(target=run, args=(j,)) for j in jobs]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return sorted(codes)


def test_ten_people_want_the_same_time(clinic, people):
    crowd = [people(f"p{n}") for n in range(8)]
    assert together(*[lambda p=p: book(p, clinic.id) for p in crowd]) == [201] + [409] * 7
    assert sql("SELECT count(*) FROM appointments")[0][0] == 1


def test_one_person_cannot_get_around_the_limits_by_speed(clinic, second, people):
    show(second)
    person = people()
    jobs = [lambda n=n: book(person, clinic.id, at(3 + n)) for n in range(4)] + [lambda: book(person, second.id, at(3))]
    together(*jobs)
    rows = sql("SELECT doctor_id, starts_at FROM appointments")
    assert len(rows) <= 2 and len({r[0] for r in rows}) == len(rows) and len({r[1] for r in rows}) == len(rows)


def test_accept_and_cancel_at_once(clinic, people):
    person = people()
    for n in range(4):
        visit = booked(person, clinic.id, at(3 + n))
        codes = together(lambda: act(clinic, visit, "accept", "doctor/"), lambda: act(person, visit, "cancel"))
        assert codes == [200, 409]
        for v in person.get("/api/appointments").json()["upcoming"]:
            act(person, v, "cancel")


def test_two_moves_to_the_same_time(clinic, people):
    a, b = people("a1"), people("b1")
    va, vb = booked(a, clinic.id, at(3)), booked(b, clinic.id, at(4))
    target = at(5).isoformat()
    assert together(lambda: act(a, va, "reschedule", starts_at=target),
                    lambda: act(b, vb, "reschedule", starts_at=target)) == [200, 409]


def test_booking_while_the_doctor_is_suspended(admin, clinic, people):  # noqa: F811
    for n in range(4):
        crowd = [people(f"s{n}{k}") for k in range(4)]
        together(*[lambda p=p, k=k: book(p, clinic.id, at(3 + k)) for k, p in enumerate(crowd)],
                 lambda: admin.post(f"/api/admin/users/{clinic.id}/suspend", json=REASON))
        assert sql("SELECT count(*) FROM appointments WHERE status IN ('requested', 'confirmed')")[0][0] == 0
        admin.post(f"/api/admin/users/{clinic.id}/reactivate")


def test_booking_while_time_off_is_added(clinic, people):
    for n in range(4):
        person = people(f"t{n}")
        codes = together(lambda: book(person, clinic.id, at(3 + n)), lambda: clinic.post(
            "/api/doctor/time-off", json=dict(start_date=str(day(3 + n)), end_date=str(day(3 + n)))))
        assert codes in ([201, 409],)


# --- Who may do what ---
def test_visits_of_others_do_not_exist(clinic, second, people):
    person, stranger = people(), people("stranger")
    visit = booked(person, clinic.id)
    for what, body in (("cancel", {}), ("reschedule", {"starts_at": at(5).isoformat()}), ("stop-sharing", {})):
        assert act(stranger, visit, what, **body).status_code == 404
        assert act(clinic, visit, what, **body).status_code == 404  # the doctor is not the patient
    for what, body in (("accept", {}), ("decline", REASON), ("cancel", REASON), ("complete", {})):
        assert act(second, visit, what, "doctor/", **body).status_code == 404
        assert act(person, visit, what, "doctor/", **body).status_code == 403
    assert second.get("/api/doctor/appointments").json()["items"] == []
    assert stranger.get("/api/appointments").json()["upcoming"] == []


def test_every_route_needs_the_right_person(clinic, people, new_client):
    from app.main import app

    person, nobody, seen = people(), new_client(), 0
    for path, methods in app.openapi()["paths"].items():
        if "appointments" not in path and "booking" not in path:
            continue
        url = re.sub(r"\{\w+\}", "1", path)
        for method in methods:
            seen += 1
            assert nobody.request(method, url, json={}).status_code == 401, path
            if path.startswith("/api/admin"):
                assert person.request(method, url, json={}).status_code == 403
                assert clinic.request(method, url, json={}).status_code == 403
            elif path.startswith("/api/doctor/"):
                assert person.request(method, url, json={}).status_code == 403
    assert seen == 19


def test_other_websites_cannot_book(clinic, people):
    person = people()
    r = person.post("/api/appointments", json={}, headers={"Origin": "https://evil.example"})
    assert r.status_code in (403, 422) and sql("SELECT count(*) FROM appointments")[0][0] == 0
    r = person.post("/api/appointments/1/stop-sharing", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


@pytest.mark.parametrize("change", [
    "UPDATE doctor_profiles SET status = 'revoked' WHERE user_id = %s", "UPDATE users SET role = 'patient' WHERE id = %s",
    "UPDATE users SET suspended_at = now() WHERE id = %s", "UPDATE doctor_profiles SET accepting_bookings = false WHERE user_id = %s",
    "UPDATE doctor_profiles SET bookings_blocked_at = now() WHERE user_id = %s"])
def test_unavailable_doctors_cannot_be_found_or_booked(clinic, people, change):
    person = people()
    sql(change, clinic.id)
    assert person.get("/api/booking/doctors").json()["items"] == []
    assert person.get(f"/api/booking/doctors/{clinic.id}").status_code == 404
    assert book(person, clinic.id).status_code == 409


def test_suspension_cancels_coming_visits_on_both_sides(admin, clinic, people):  # noqa: F811
    person, other = people(), people("other")
    booked(person, clinic.id), confirmed(clinic, other, at(4))
    admin.post(f"/api/admin/users/{person.id}/suspend", json=REASON)
    assert news(clinic)[0] == "appointment_cancelled" and book(person, clinic.id).status_code == 401
    admin.post(f"/api/admin/users/{clinic.id}/suspend", json=REASON)
    old, = other.get("/api/appointments").json()["previous"]
    assert (old["status"], old["closed_by"]) == ("cancelled", "admin") and news(other)[0] == "appointment_cancelled"
    assert REASON["reason"] not in other.get("/api/appointments").text  # why the doctor was suspended stays private


def test_ending_verification_cancels_visits_and_hides(admin, clinic, second, people):  # noqa: F811
    show(second)
    person = people()
    booked(person, clinic.id)
    # The doctor's own visit as a patient of someone else is not touched.
    mine = booked(clinic, second.id, at(6))
    version = admin.get(f"/api/admin/doctors/{clinic.id}").json()["version"]
    assert admin.post(f"/api/admin/doctors/{clinic.id}/revoke", json=dict(version=version, reason="Licence ended")).status_code == 200
    assert person.get("/api/appointments").json()["previous"][0]["status"] == "cancelled"
    login(clinic, clinic.email)
    assert [v["id"] for v in clinic.get("/api/appointments").json()["upcoming"]] == [mine["id"]]
    assert clinic.get("/api/doctor/appointments").status_code == 403
    # Later unchecked edits never reach the patient's history.
    clinic.put("/api/doctor/application", json=dict(
        full_name="Dr. Fake Famous", phone="01712345678", bmdc_type="medical", bmdc_number="12345",
        specialization="Oncology", qualifications="MBBS", experience_years=1, workplace="Else", workplace_address="Elsewhere 1"))
    assert "Fake" not in person.get("/api/appointments").text


# --- Privacy ---
def test_doctor_sees_only_what_was_shared(clinic, people):
    person = people()
    person.put("/api/auth/profile", json=dict(blood_group="AB-", area="SecretArea", date_of_birth="1990-01-01"))
    person.post("/api/chat", json=dict(message="Find a doctor for my SecretIllness"))
    visit = booked(person, clinic.id)
    item, = clinic.get("/api/doctor/appointments").json()["items"]
    assert set(item) == {"id", "version", "starts_at", "ends_at", "status", "patient_name", "contact_phone", "note",
                         "reason", "closed_by", "moved", "can_complete", "can_cancel", "fee", "payment"}
    assert item["patient_name"] == "Rahima Begum" and item["contact_phone"] == "+8801712345678"
    text = clinic.get("/api/doctor/appointments").text + clinic.get("/api/account/export").text
    assert not re.search("Secret|AB-|1990|rahima@example|Rahima Account", text)
    act(person, visit, "cancel")
    old, = clinic.get("/api/doctor/appointments?view=previous").json()["items"]
    assert (old["patient_name"], old["contact_phone"], old["note"]) == (None, None, None)


def test_stop_sharing_erases(clinic, people, monkeypatch):
    person = people()
    visit = confirmed(clinic, person)
    assert act(person, visit, "stop-sharing").status_code == 409
    monkeypatch.setattr(booking, "now", lambda: at(3) + timedelta(hours=1))
    assert clinic.get("/api/doctor/appointments?view=previous").json()["items"][0]["note"]
    assert act(person, visit, "stop-sharing").json()["sharing"] is False
    old, = clinic.get("/api/doctor/appointments?view=previous").json()["items"]
    assert (old["patient_name"], old["note"]) == (None, None)
    assert sql("SELECT shared_name, contact_phone, note FROM appointments") == [(None, None, None)]


def test_notes_are_erased_after_90_days(clinic, people):
    from app.database import SessionLocal

    booked(people(), clinic.id)
    with SessionLocal() as db:
        assert booking.forget_shared(db) == 0
        sql("UPDATE appointments SET starts_at = now() - interval '92 days', ends_at = now() - interval '91 days'")
        assert booking.forget_shared(db) == 1
    assert sql("SELECT contact_phone, note FROM appointments") == [(None, None)]


def test_log_and_emails_reveal_nothing(clinic, people, monkeypatch):
    from app import mailer
    from app.config import settings

    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "M <no-reply@example.com>"
    sent = []
    monkeypatch.setattr(booking, "send_link_email", lambda *a: sent.append(a))
    person = people()
    visit = booked(person, clinic.id)
    act(clinic, visit, "decline", "doctor/", reason="Private medical reason")
    assert [(s[0], s[1]) for s in sent] == [("applicant@example.com", "appointment_request"), ("rahima@example.com", "appointment_update")]
    texts = "".join(sum((list(mailer._TEXT[s[1], lang]) for s in sent for lang in ("en", "bn")), [])) + str(sent)
    assert not re.search("Rahima Begum|Chest|Private|1712345678|Cardiology|Dr\\.", texts)
    entries = str([r for r in log() if r[0].startswith("appointment")])
    assert not re.search("Rahima|Chest|Private|1712345678|Cardiology", entries) and str(clinic.id) not in [r[3] for r in log("appointment.requested")]


def test_no_email_to_unconfirmed_or_suspended():
    who = lambda **k: SimpleNamespace(**dict(email="a@b.c", email_verified=True, suspended_at=None, role="patient") | k)
    from app.config import settings

    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "x"
    assert booking.email_job(who(), "appointment_update")
    assert not booking.email_job(who(email_verified=False), "appointment_update")
    assert not booking.email_job(who(suspended_at=1), "appointment_update") and not booking.email_job(None, "appointment_update")


def test_download_has_the_patients_visits(clinic, people):
    person = people()
    booked(person, clinic.id)
    item, = person.get("/api/account/export").json()["appointments"]
    assert item["note"].startswith("Chest") and item["doctor_name"] == "Dr. Test Applicant"
    assert clinic.get("/api/account/export").json()["appointments"] == []


# --- Accounts that leave, places that change ---
def leave(client):
    assert client.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200


def test_patient_leaves(clinic, people):
    person = people()
    booked(person, clinic.id)
    leave(person)
    assert news(clinic)[0] == "appointment_cancelled" and sql("SELECT count(*) FROM appointments")[0][0] == 0
    assert book(people("other"), clinic.id).status_code == 201


def test_doctor_leaves_and_the_patient_keeps_the_record(clinic, people):
    person = people()
    confirmed(clinic, person)
    leave(clinic)
    old, = person.get("/api/appointments").json()["previous"]
    assert (old["status"], old["doctor_name"], old["doctor_id"]) == ("cancelled", "Dr. Test Applicant", None)
    assert news(person)[0] == "appointment_cancelled"


def test_new_address_reaches_waiting_patients(clinic, people):
    person = people()
    booked(person, clinic.id)
    clinic.put("/api/doctor/contact", json=dict(phone="01712345678", workplace_address="99 New Road, Dhaka", bio="Hi"))
    assert news(person) == ["appointment_place_changed"]
    assert person.get("/api/appointments").json()["upcoming"][0]["workplace_address"] == "99 New Road, Dhaka"
    clinic.put("/api/doctor/contact", json=dict(phone="01812345678", workplace_address="99 New Road, Dhaka", bio="Hi"))
    assert len(news(person)) == 1


# --- Admins ---
def test_admin_sees_visits_but_not_patients(admin, clinic, people):  # noqa: F811
    person = people()
    booked(person, clinic.id)
    r = admin.get("/api/admin/appointments")
    item, = r.json()["items"]
    assert set(item) == {"id", "version", "doctor_id", "doctor_name", "starts_at", "status", "closed_by", "created_at",
                         "can_cancel", "bookings_blocked"}
    assert not re.search("Rahima|Chest|1712345678|Cardiology", r.text)
    assert admin.get("/api/admin/appointments?state=confirmed").json()["total"] == 0
    assert admin.get("/api/admin/appointments?state=requested").json()["total"] == 1
    assert admin.post(f"/api/admin/appointments/{item['id']}/patient-account").json() == {"account_id": person.id}
    assert len(log("appointment.patient_looked_up")) == 1


def test_admin_cancels_with_a_reason(admin, clinic, people):  # noqa: F811
    person = people()
    visit = booked(person, clinic.id)
    assert act(admin, visit, "cancel", "admin/").status_code == 422
    assert act(admin, visit, "cancel", "admin/", **REASON).json()["status"] == "cancelled"
    assert news(person) == ["appointment_cancelled"] and news(clinic)[0] == "appointment_cancelled"
    assert act(admin, dict(visit, version=2), "cancel", "admin/", **REASON).status_code == 409


def test_admin_stops_a_doctors_bookings(admin, clinic, people):  # noqa: F811
    person = people()
    visit = booked(person, clinic.id)
    url = f"/api/admin/appointments/doctors/{clinic.id}"
    assert admin.post(url + "/block", json=REASON).status_code == 200
    assert person.get("/api/booking/doctors").json()["items"] == []
    r = clinic.put("/api/doctor/booking", json={"accepting": True, "consent": True})
    assert r.status_code == 409 and "admin has stopped" in r.json()["detail"]
    assert act(clinic, visit, "accept", "doctor/").status_code == 200
    assert admin.post(url + "/unblock").status_code == 200
    assert person.get("/api/booking/doctors").json()["items"] == []  # the doctor decides again
    show(clinic)
    assert len(person.get("/api/booking/doctors").json()["items"]) == 1
    assert admin.post(f"/api/admin/appointments/doctors/{person.id}/block", json=REASON).status_code == 409


# --- The database's own rules ---
def row(patient_id, doctor_id, start, end, state="requested"):
    sql("INSERT INTO appointments (patient_id, doctor_id, starts_at, ends_at, status, consent_at) "
        "VALUES (%s, %s, %s, %s, %s, now())", patient_id, doctor_id, start, end, state)


def test_database_refuses_overlaps(clinic, second, people):
    a, b = people(), people("other")
    row(a.id, clinic.id, "2027-05-01 10:00Z", "2027-05-01 10:30Z")
    with pytest.raises(psycopg.errors.ExclusionViolation, match="doctor_overlap"):
        row(b.id, clinic.id, "2027-05-01 10:15Z", "2027-05-01 10:45Z", "confirmed")
    with pytest.raises(psycopg.errors.ExclusionViolation, match="patient_overlap"):
        row(a.id, second.id, "2027-05-01 10:29Z", "2027-05-01 10:45Z")
    row(b.id, clinic.id, "2027-05-01 10:30Z", "2027-05-01 11:00Z")  # touching is fine
    row(b.id, clinic.id, "2027-05-01 10:00Z", "2027-05-01 10:30Z", "declined")


def test_two_doctors_leaving_does_not_clash(clinic, second, people):
    a, b = people(), people("other")
    row(a.id, clinic.id, "2020-05-01 10:00Z", "2020-05-01 10:30Z", "confirmed")
    row(b.id, second.id, "2020-05-01 10:00Z", "2020-05-01 10:30Z", "confirmed")
    leave(clinic), leave(second)
    assert sql("SELECT count(*) FROM appointments WHERE doctor_id IS NULL")[0][0] == 2


def test_consent_is_required_by_the_database(clinic, people):
    with pytest.raises(psycopg.errors.NotNullViolation):
        sql("INSERT INTO appointments (patient_id, doctor_id, starts_at, ends_at) VALUES (%s, %s, now(), now() + interval '1 hour')",
            people().id, clinic.id)


def test_if_the_checks_ever_miss_the_database_still_answers_clearly(clinic, people, monkeypatch):
    from app import appointments

    booked(people(), clinic.id)
    monkeypatch.setattr(appointments, "_slot_end", lambda *a, **k: at(3, "10:20"))
    r = book(people("other"), clinic.id)
    assert r.status_code == 409 and "no longer free" in r.json()["detail"]


def test_migration_keeps_phase_3_data_and_runs_twice():
    from conftest import DB_DIR

    name = "medinexa_pytest_005"
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    files = [DB_DIR / "schema.sql", *sorted(p for p in (DB_DIR / "migrations").glob("0*.sql")
                                          if "rollback" not in p.name and p.name < "006")]
    with psycopg.connect(url, autocommit=True) as conn:
        for file in files[:-1]:
            conn.execute(file.read_text())
        conn.execute("INSERT INTO users (full_name, email, password_hash, role) VALUES ('P', 'p@x.y', 'h', 'patient'), ('D', 'd@x.y', 'h', 'doctor')")
        conn.execute("INSERT INTO doctor_profiles (user_id, status, full_name, phone, bmdc_type, bmdc_number, specialization, "
                     "qualifications, experience_years, workplace, workplace_address) VALUES (2, 'approved', 'D', '1', 'medical', '9', 'Cardiology', 'MBBS', 1, 'W', 'A')")
        conn.execute("INSERT INTO appointments (patient_id, doctor_id, starts_at, ends_at, note, consent_at) VALUES (1, 2, now(), now() + interval '20 min', 'kept', now())")
        conn.execute("INSERT INTO notifications (user_id, kind) VALUES (2, 'doctor_approved')")
        for _ in range(2):
            conn.execute(files[-1].read_text())
        assert conn.execute("SELECT note, status, version, shared_name FROM appointments").fetchall() == [("kept", "requested", 1, None)]
        assert conn.execute("SELECT accepting_bookings FROM doctor_profiles").fetchall() == [(False,)]
        assert conn.execute("SELECT count(*) FROM notifications").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM pg_constraint WHERE conrelid = 'appointments'::regclass AND contype IN ('x', 'f')").fetchone() == (4,)
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


def test_app_refuses_to_start_without_file_005(monkeypatch):
    from sqlalchemy import create_engine

    from app import main
    from conftest import DB_DIR

    name = "medinexa_pytest_old"
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute((DB_DIR / "schema.sql").read_text())
        for n in ("001_phase_1a", "002_phase_1", "003_phase_2", "004_phase_3"):
            conn.execute((DB_DIR / f"migrations/{n}.sql").read_text())
    other = create_engine(url.replace("postgresql://", "postgresql+psycopg://"))
    monkeypatch.setattr(main, "engine", other)
    with pytest.raises(RuntimeError, match="not up to date.*donor_profiles"):
        main._check_database_ready()
    other.dispose()
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")
