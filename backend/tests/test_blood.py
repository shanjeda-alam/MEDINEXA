"""Real blood donors: consent, search, requests, contact sharing, spam limits, complaints, admins, database rules."""

import re
import threading
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from conftest import PASSWORD, TEST_URL, register
from test_admin import admin, log, login, sql  # noqa: F401
from test_doctors import confirm_email

from app import blood, booking
from app.rate_limit import limiter

DHAKA = timezone(timedelta(hours=6))
REASON = {"reason": "Asked for money"}


def day(n):
    return str(datetime.now(DHAKA).date() + timedelta(days=n))


def birth(age, extra=0):
    now = datetime.now(DHAKA).date()
    return str(now.replace(year=now.year - age) + timedelta(days=extra))


@pytest.fixture
def people(new_client):
    def make(name):
        client = new_client()
        client.email = f"{name}@example.com"
        limiter.clear("register:testclient")
        client.id = register(client, client.email, name=f"{name.title()} Account").json()["user"]["id"]
        confirm_email(client.id)
        return client

    return make


def donor_body(n=1, **changes):
    return dict(full_name="Abdul Karim Private", shown_name=f"Karim{n}", blood_group="O+", phone=f"0171100{n:04d}",
                division="Dhaka", district="Narayanganj", area="Chashara", date_of_birth=birth(30), last_donation=None,
                truthful=True, consent=True) | changes


def need(**changes):
    return dict(blood_group="O+", units=2, hospital="Test General Hospital", division="Dhaka", district="Narayanganj",
                area="Chashara", needed_on=day(2), relation="family", contact_name="Salma Private",
                contact_phone="01812345678", note="Surgery in the morning", authorized=True, consent=True) | changes


@pytest.fixture
def service(admin):  # noqa: F811
    assert admin.put("/api/admin/blood/switch", json={"open": True}).status_code == 200
    return admin


@pytest.fixture
def donors(service, people):
    def make(count=1, start=1, **changes):
        made = []
        for n in range(start, start + count):
            client = people(f"donor{n}")
            r = client.put("/api/donor", json=donor_body(n, **changes))
            assert r.status_code == 200, r.text
            made.append(client)
        return made

    return make


def ask(client, **changes):
    r = client.post("/api/blood/requests", json=need(**changes))
    assert r.status_code == 201, r.text
    return r.json()


def news(client):
    return [n["kind"] for n in client.get("/api/notifications").json()["items"]]


def answer(client, what, **body):
    contact = client.get("/api/donor").json()["asks"][0]
    return client.post(f"/api/donor/asks/{contact['id']}/{what}", json=body)


def find(client, **q):
    return client.get("/api/blood/donors", params=dict(blood_group="O+", division="Dhaka") | q)


# --- Closed, then open: samples and real donors never mix ---
def test_closed_until_an_admin_opens(patient, people):
    person = people("p")
    assert person.get("/api/auth/options").json()["blood"] is False
    for r in (person.put("/api/donor", json=donor_body()), find(person), person.post("/api/blood/requests", json=need())):
        assert r.status_code == 409 and "not open" in r.json()["detail"]
    assert person.get("/api/blood-bank").json()["total"] == 512  # the labelled demo, as before


def test_samples_disappear_when_real_donors_open(service, people):
    person = people("p")
    assert person.get("/api/auth/options").json()["blood"] is True
    assert person.get("/api/blood-bank").json()["items"] == [] and find(person).json()["total"] == 0
    old = dict(blood_group="O+", units_needed=1, hospital="Test", division="Dhaka", district="Dhaka")
    assert person.post("/api/blood-requests", json=old).status_code == 409
    for language, words in (("en", "cannot promise"), ("bn", "নিশ্চয়তা")):
        reply = person.post("/api/chat", json=dict(message="Find O+ blood donors in Dhaka", language=language)).json()
        text = reply["assistant_message"]["message"]
        assert words in text and "Demo Donor" not in text and reply["suggested_route"] == "/dashboard/blood-bank"


def test_old_demo_requests_stay_private(admin, people, donors):  # noqa: F811
    admin.put("/api/admin/blood/switch", json={"open": False})
    person = people("old")
    person.post("/api/blood-requests", json=dict(blood_group="O+", units_needed=1, hospital="OldSecret", division="Dhaka", district="Narayanganj"))
    admin.put("/api/admin/blood/switch", json={"open": True})
    donor, = donors()
    assert donor.get("/api/donor").json()["asks"] == []
    assert "OldSecret" not in admin.get("/api/admin/blood/requests").text
    assert person.get("/api/blood-requests").json()[0]["hospital"] == "OldSecret"


# --- Registration ---
@pytest.mark.parametrize("bad", [
    dict(consent=False), dict(truthful=False), dict(date_of_birth=birth(18, 1)), dict(date_of_birth=birth(61)),
    dict(blood_group="C+"), dict(phone="12345"), dict(district="Atlantis"), dict(division="Sylhet"),
    dict(shown_name="Call 01711-000001"), dict(shown_name="কল ০১৭১১০০০০০১"), dict(area="House 12, Road 4"), dict(area="Flat 3B"),
    dict(area="বাসা ১২"), dict(last_donation=day(1)), dict(full_name="<b>x</b>"), dict(last_donation="1950-01-01")])
def test_registration_checks(service, people, bad):
    assert people("p").put("/api/donor", json=donor_body(**bad)).status_code == 422


@pytest.mark.parametrize("dob", [birth(18), birth(61, 1)])
def test_age_limits_are_inclusive(service, people, dob):
    assert people("p").put("/api/donor", json=donor_body(date_of_birth=dob)).status_code == 200


def test_email_must_be_confirmed(service, patient):
    r = patient.put("/api/donor", json=donor_body())
    assert r.status_code == 409 and "confirm your email" in r.json()["detail"]
    assert find(patient).status_code == 409 and patient.post("/api/blood/requests", json=need()).status_code == 409


def test_one_phone_one_donor(donors, people):
    donors()
    r = people("copy").put("/api/donor", json=donor_body(1))
    assert r.status_code == 409 and "already used" in r.json()["detail"]


def test_no_donors_are_invented(service, people):
    assert sql("SELECT count(*) FROM donor_profiles") == [(0,)]
    assert ask(people("p"))["donors"] == []


# --- Searching ---
def test_search_shows_only_what_was_agreed(donors, people):
    donors()
    r = find(people("p"), district="Narayanganj", area="chash")
    item, = r.json()["items"]
    assert set(item) == {"id", "shown_name", "blood_group", "division", "district", "area", "near", "resting"}
    assert item["near"] is True
    assert not re.search("Private|1711|donor1@|" + birth(30), r.text)


def test_search_needs_a_group_and_a_place(service, people):
    person = people("p")
    assert person.get("/api/blood/donors").status_code == 422
    assert person.get("/api/blood/donors?blood_group=O%2B").status_code == 422


def test_filters_and_nearby_first(donors, people):
    donors(1, 1, area="Bandar"), donors(1, 2), donors(1, 3, district="Dhaka", area=None), donors(1, 4, blood_group="A+")
    person = people("p")
    names = lambda **q: [d["shown_name"] for d in find(person, **q).json()["items"]]
    assert names(district="Narayanganj", area="Chashara") == ["Karim2", "Karim1"]
    assert sorted(names()) == ["Karim1", "Karim2", "Karim3"] and names(blood_group="A+") == ["Karim4"]
    assert names(district="Gazipur") == [] and names(area="%") != []


def test_recent_donors_rest(donors, people):
    donor, = donors(last_donation=day(-119))
    person = people("p")
    assert find(person).json()["items"] == [] and find(person, available="all").json()["items"][0]["resting"] is True
    assert ask(person)["donors"] == []
    assert donor.get("/api/donor").json()["profile"]["resting_until"] == day(1)
    donor.put("/api/donor", json=donor_body(last_donation=day(-120)))
    assert len(find(person).json()["items"]) == 1


@pytest.mark.parametrize("change", [
    "UPDATE donor_profiles SET paused = true", "UPDATE users SET donor_blocked_at = now() WHERE email LIKE 'donor%%'",
    "UPDATE donor_profiles SET confirmed_at = now() - interval '181 days'",
    "UPDATE donor_profiles SET date_of_birth = date_of_birth - interval '31 years'",
    "UPDATE users SET suspended_at = now() WHERE email LIKE 'donor%%'",
    "UPDATE users SET email_verified_at = NULL WHERE email LIKE 'donor%%'"])
def test_unavailable_donors_are_never_shown_or_asked(donors, people, change):
    donors()
    person = people("p")
    donor_id = find(person).json()["items"][0]["id"]
    sql(change)
    assert find(person, available="all").json()["items"] == []
    request = ask(person)
    assert request["donors"] == []
    assert person.post(f"/api/blood/requests/{request['id']}/ask", json=dict(donor_id=donor_id)).status_code == 409


def test_searching_is_limited(service, people):
    person = people("p")
    assert [find(person).status_code for _ in range(21)][-2:] == [200, 429]


def test_pausing_and_coming_back(donors, people):
    donor, = donors()
    person = people("p")
    donor.post("/api/donor/pause", json=dict(paused=True))
    assert find(person).json()["items"] == []
    donor.post("/api/donor/pause", json=dict(paused=False))
    assert len(find(person).json()["items"]) == 1


# --- Requests and controlled contact ---
def test_nothing_private_before_the_donor_accepts(donors, people):
    donor, = donors()
    person = people("p")
    request = ask(person)
    seen = donor.get("/api/donor")
    item = seen.json()["asks"][0]
    assert (item["contact_name"], item["contact_phone"]) == (None, None) and item["note"] == "Surgery in the morning"
    assert not re.search("Salma|1812345678|p@example", seen.text)
    assert (request["donors"][0]["phone"], request["donors"][0]["full_name"]) == (None, None)
    assert news(donor) == ["blood_asked"]


def test_accept_shares_with_that_person_only(donors, people):
    donor, second = donors(2)
    person, stranger = people("p"), people("stranger")
    ask(person)
    assert answer(donor, "accept").status_code == 422  # sharing must be agreed
    item = answer(donor, "accept", share=True).json()
    assert (item["contact_name"], item["contact_phone"]) == ("Salma Private", "+8801812345678")
    mine = person.get("/api/blood/requests").json()["items"][0]["donors"]
    assert [d["phone"] for d in mine] == ["+88017110" + "00001", None] and mine[0]["full_name"] == "Abdul Karim Private"
    assert news(person) == ["blood_donor_accepted"]
    everything = "".join(c.get(u).text for c in (stranger, second) for u in (
        "/api/blood/requests", "/api/donor", "/api/account/export", "/api/blood/donors?blood_group=O%2B&division=Dhaka"))
    assert "1711000001" not in everything and "1812345678" not in everything


@pytest.mark.parametrize("end", ["stop", "withdraw", "close", "pass", "suspend", "admin", "delete"])
def test_sharing_ends(donors, people, admin, monkeypatch, end):  # noqa: F811
    donor, = donors()
    person = people("p")
    request = ask(person)
    answer(donor, "accept", share=True)
    if end == "stop":
        assert answer(donor, "stop").status_code == 200
    elif end == "withdraw":
        assert donor.delete("/api/donor").status_code == 200
    elif end == "close":
        person.post(f"/api/blood/requests/{request['id']}/close", json=dict(result="fulfilled"))
        assert news(donor)[0] == "blood_request_closed"
    elif end == "pass":
        real = booking.now
        monkeypatch.setattr(blood, "now", lambda: real() + timedelta(days=4))
    elif end == "suspend":
        admin.post(f"/api/admin/users/{donor.id}/suspend", json=REASON)
    elif end == "admin":
        admin.post(f"/api/admin/blood/donors/{donor.id}/stop", json=REASON)
    else:
        assert donor.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    text = person.get("/api/blood/requests").text
    assert "1711000001" not in text and "Abdul" not in text
    if end not in ("suspend", "delete"):
        assert "1812345678" not in donor.get("/api/donor").text and "Salma" not in donor.get("/api/donor").text
    if end not in ("close", "pass"):
        assert news(person)[0] == "blood_donor_stopped"


def test_withdrawing_deletes_the_details(donors, people):
    donor, = donors()
    ask(people("p"))
    assert donor.delete("/api/donor").status_code == 200
    assert sql("SELECT count(*) FROM donor_profiles") == [(0,)]
    assert donor.get("/api/donor").json()["profile"] is None and donor.delete("/api/donor").status_code == 404
    assert [r[0] for r in log() if r[0].startswith("donor")] == ["donor.registered", "donor.withdrawn"]


def test_withdrawing_works_while_the_service_is_closed(donors, admin):  # noqa: F811
    donor, = donors()
    admin.put("/api/admin/blood/switch", json={"open": False})
    assert donor.delete("/api/donor").status_code == 200


def test_decline_is_quiet_and_can_be_for_good(donors, people):
    donor, = donors()
    person = people("p")
    request = ask(person)
    assert answer(donor, "decline", never_again=True).json()["status"] == "declined"
    assert news(person) == []
    person.post(f"/api/blood/requests/{request['id']}/close", json=dict(result="cancelled"))
    assert ask(person, contact_phone="01812345679")["donors"] == []
    assert len(ask(people("other"), contact_phone="01812345670")["donors"]) == 1


def test_only_the_same_group_and_district_are_asked(donors, people):
    donors(1, 1), donors(1, 2, blood_group="A+"), donors(1, 3, district="Dhaka")
    assert [d["shown_name"] for d in ask(people("p"))["donors"]] == ["Karim1"]


def test_at_most_ten_are_asked_and_nearest_first(donors, people):
    donors(3, 1, area="Bandar"), donors(9, 4)
    names = [d["shown_name"] for d in ask(people("p"))["donors"]]
    assert len(names) == 10 and names[:9] == [f"Karim{n}" for n in range(4, 13)]


def test_a_donor_is_not_disturbed_too_often(donors, people):
    donor, = donors()
    for n in range(4):
        made = ask(people(f"p{n}"), contact_phone=f"0181234560{n}")
    assert made["donors"] == [] and news(donor) == ["blood_asked"] * 3


def test_asking_one_more_from_the_search(donors, people):
    donors(1, 1, district="Dhaka", area=None), donors(1, 2, blood_group="A+")
    person = people("p")
    request = ask(person)
    url = f"/api/blood/requests/{request['id']}/ask"
    donor_id = find(person, district="Dhaka").json()["items"][0]["id"]
    other = find(person, blood_group="A+").json()["items"][0]["id"]
    assert person.post(url, json=dict(donor_id=donor_id)).status_code == 200
    assert person.post(url, json=dict(donor_id=donor_id)).status_code == 409
    assert person.post(url, json=dict(donor_id=other)).status_code == 409
    assert person.post(url, json=dict(donor_id=9999)).status_code == 404
    assert people("x").post(url, json=dict(donor_id=donor_id)).status_code == 404


@pytest.mark.parametrize("bad", [
    dict(consent=False), dict(authorized=False), dict(units=0), dict(units=11), dict(needed_on=day(-1)),
    dict(needed_on=day(31)), dict(contact_phone="999"), dict(relation="broker"), dict(district="Nowhere"),
    dict(note="Call me 01812 345 678"), dict(hospital="x"), dict(note="z" * 301), dict(blood_group="")])
def test_request_checks(service, people, bad):
    assert people("p").post("/api/blood/requests", json=need(**bad)).status_code == 422


def test_duplicates_and_spam(service, people):
    person, other = people("p"), people("other")
    first = ask(person)
    assert "already have an open request" in person.post("/api/blood/requests", json=need()).json()["detail"]
    r = other.post("/api/blood/requests", json=need())  # another account, the same phone and group
    assert r.status_code == 409 and "this phone number" in r.json()["detail"]
    ask(person, blood_group="A+")
    assert "2 open requests" in person.post("/api/blood/requests", json=need(blood_group="B+")).json()["detail"]
    person.post(f"/api/blood/requests/{first['id']}/close", json=dict(result="cancelled"))
    ask(person)
    limiter.clear()  # a restart of the server does not reset the daily limit
    person.post("/api/blood/requests/2/close", json=dict(result="cancelled"))
    assert person.post("/api/blood/requests", json=need(blood_group="B+")).status_code == 429


def test_closing_ends_waiting_questions(donors, people):
    donor, = donors()
    person = people("p")
    request = ask(person)
    url = f"/api/blood/requests/{request['id']}/close"
    assert people("x").post(url, json=dict(result="cancelled")).status_code == 404
    assert person.post(url, json=dict(result="cancelled")).json()["status"] == "cancelled"
    assert person.post(url, json=dict(result="fulfilled")).status_code == 409
    item = donor.get("/api/donor").json()["asks"][0]
    assert (item["status"], item["request_status"], item["note"]) == ("closed", "cancelled", None)
    assert donor.post(f"/api/donor/asks/{item['id']}/accept", json=dict(share=True)).status_code == 409


def test_i_donated_starts_the_rest(donors, people):
    donor, = donors()
    person = people("p")
    ask(person)
    assert answer(donor, "donated").status_code == 409
    answer(donor, "accept", share=True)
    assert answer(donor, "donated").json()["status"] == "donated"
    assert donor.get("/api/donor").json()["profile"]["last_donation"] == day(0)
    assert find(person).json()["items"] == [] and news(person)[0] == "blood_donated"
    assert "1711000001" not in person.get("/api/blood/requests").text


def test_days_are_bangladesh_days(service, people, monkeypatch):
    # 7 pm in UTC on the 9th is already the 10th in Bangladesh.
    monkeypatch.setattr(blood, "now", lambda: datetime(2027, 3, 9, 19, 0, tzinfo=timezone.utc))
    person = people("p")
    assert person.post("/api/blood/requests", json=need(needed_on="2027-03-09")).status_code == 422
    assert person.post("/api/blood/requests", json=need(needed_on="2027-03-10")).status_code == 201


# --- At the same moment ---
def together(*jobs):
    codes, gate = [], threading.Barrier(len(jobs))

    def run(job):
        gate.wait()
        codes.append(job().status_code)

    threads = [threading.Thread(target=run, args=(j,)) for j in jobs]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return sorted(codes)


def test_the_same_request_sent_many_times_at_once(donors, people):
    donors(3)
    person = people("p")
    assert together(*[lambda: person.post("/api/blood/requests", json=need())] * 6) == [201] + [409] * 5
    assert sql("SELECT count(*) FROM donor_contacts") == [(3,)]


def test_accept_and_close_at_once(donors, people):
    donor, = donors()
    for n in range(3):
        person = people(f"p{n}")
        request = ask(person, contact_phone=f"0181234560{n}")
        contact = donor.get("/api/donor").json()["asks"][0]["id"]
        together(lambda: donor.post(f"/api/donor/asks/{contact}/accept", json=dict(share=True)),
                 lambda: person.post(f"/api/blood/requests/{request['id']}/close", json=dict(result="cancelled")))
        assert "1711000001" not in person.get("/api/blood/requests").text
        assert "18123456" not in donor.get("/api/donor").text


def test_accept_and_withdraw_at_once(donors, people):
    for n in range(1, 4):
        donor, = donors(1, n)
        person = people(f"p{n}")
        ask(person, contact_phone=f"0181234560{n}")
        contact = donor.get("/api/donor").json()["asks"][0]["id"]
        codes = together(lambda: donor.post(f"/api/donor/asks/{contact}/accept", json=dict(share=True)),
                         lambda: donor.delete("/api/donor"))
        assert codes in ([200, 200], [200, 409]) and "171100" not in person.get("/api/blood/requests").text


# --- Who may do what ---
def test_every_route_needs_the_right_person(service, people, new_client):
    from app.main import app

    person, nobody, seen = people("p"), new_client(), 0
    for path, methods in app.openapi()["paths"].items():
        if not re.search(r"/blood/|/donor|admin/blood", path):
            continue
        for method in methods:
            seen += 1
            url = re.sub(r"\{\w+\}", "1", path)
            assert nobody.request(method, url, json={}).status_code == 401, path
            if path.startswith("/api/admin"):
                assert person.request(method, url, json={}).status_code == 403, path
    assert seen == 25


def test_asks_belong_to_one_donor(donors, people):
    donor, = donors()
    person, stranger = people("p"), people("stranger")
    ask(person)
    contact = donor.get("/api/donor").json()["asks"][0]["id"]
    for what, body in (("accept", dict(share=True)), ("decline", {}), ("stop", {}), ("donated", {})):
        for client in (person, stranger):
            assert client.post(f"/api/donor/asks/{contact}/{what}", json=body).status_code == 404
    assert stranger.post("/api/blood/reports", json=dict(contact_id=contact, kind="rude", details="hello")).status_code == 404


# --- Complaints and admins ---
def test_report_and_never_meet_again(donors, people, service):
    donor, = donors()
    person = people("p")
    request = ask(person)
    contact = donor.get("/api/donor").json()["asks"][0]["id"]
    body = dict(contact_id=contact, kind="money", details="Asked me for 5000 taka")
    assert donor.post("/api/blood/reports", json=body).status_code == 201
    assert donor.post("/api/blood/reports", json=body).status_code == 409
    r = service.get("/api/admin/blood/reports")
    item, = r.json()["items"]
    assert (item["reporter_id"], item["about_id"], item["people_reporting"]) == (donor.id, person.id, 1)
    assert not re.search("1711000001|1812345678|Salma|Abdul", r.text)
    person.post(f"/api/blood/requests/{request['id']}/close", json=dict(result="cancelled"))
    assert ask(person)["donors"] == []
    url = f"/api/admin/blood/reports/{item['id']}/handle"
    assert service.post(url, json=dict(result="acted")).status_code == 200
    assert service.post(url, json=dict(result="dismissed")).status_code == 409
    assert news(donor)[0] == "report_handled"


def test_admin_cannot_judge_their_own_case(donors, service):
    donor, = donors()
    ask(service)
    contact = donor.get("/api/donor").json()["asks"][0]["id"]
    donor.post("/api/blood/reports", json=dict(contact_id=contact, kind="fake", details="Not a real request"))
    item, = service.get("/api/admin/blood/reports").json()["items"]
    assert item["involves_me"] and service.post(f"/api/admin/blood/reports/{item['id']}/handle", json=dict(result="dismissed")).status_code == 409


def test_suspending_a_requester_ends_everything(donors, people, service):
    donor, = donors()
    person = people("p")
    ask(person)
    answer(donor, "accept", share=True)
    service.post(f"/api/admin/users/{person.id}/suspend", json=REASON)
    assert news(donor)[0] == "blood_request_closed" and "1812345678" not in donor.get("/api/donor").text
    assert sql("SELECT status FROM donor_requests") == [("removed",)]


def test_admin_lists_hide_private_details(donors, people, service):
    donor, = donors()
    ask(people("p"))
    text = service.get("/api/admin/blood/donors").text + service.get("/api/admin/blood/requests").text + service.get("/api/admin/blood").text
    assert not re.search("Abdul|Salma|1711000001|1812345678|Surgery|" + birth(30), text)
    assert service.get("/api/admin/blood").json() == dict(open=True, donors=1, listed=1, requests_open=1, reports_open=0)
    item, = service.get("/api/admin/blood/requests").json()["items"]
    assert (item["asked"], item["accepted"]) == (1, 0)


def test_admin_stops_and_allows_a_donor(donors, people, service):
    donor, = donors()
    url, person = f"/api/admin/blood/donors/{donor.id}", people("p")
    assert service.post(url + "/stop", json=REASON).status_code == 200
    assert find(person).json()["items"] == [] and donor.get("/api/donor").json()["profile"]["blocked_reason"] == REASON["reason"]
    donor.put("/api/donor", json=donor_body()), donor.post("/api/donor/pause", json=dict(paused=False))
    assert find(person).json()["items"] == []  # the donor cannot undo it
    service.post(url + "/allow")
    assert len(find(person).json()["items"]) == 1
    assert service.get("/api/admin/blood/donors?state=stopped").json()["total"] == 0


def test_a_stopped_donor_cannot_get_around_it_by_registering_again(donors, people, service):
    donor, = donors()
    service.post(f"/api/admin/blood/donors/{donor.id}/stop", json=REASON)
    assert donor.delete("/api/donor").status_code == 200
    item, = service.get("/api/admin/blood/donors?state=stopped").json()["items"]
    assert (item["account_id"], item["shown_name"]) == (donor.id, None)
    donor.put("/api/donor", json=donor_body())
    assert find(people("p")).json()["items"] == []


def test_admin_removes_a_request(donors, people, service):
    donors()
    person = people("p")
    request = ask(person)
    url = f"/api/admin/blood/requests/{request['id']}"
    assert service.post(url + "/remove", json={}).status_code == 422
    assert service.post(url + "/remove", json=REASON).status_code == 200
    mine = person.get("/api/blood/requests").json()["items"][0]
    assert (mine["status"], mine["reason"]) == ("removed", REASON["reason"]) and news(person) == ["blood_request_removed"]
    assert service.post(url + "/account").json() == {"account_id": person.id} and len(log("blood.account_looked_up")) == 1


def test_log_and_emails_reveal_nothing(donors, people, monkeypatch):
    from app import mailer
    from app.config import settings

    donor, = donors()
    settings.SMTP_HOST, settings.SMTP_FROM = "smtp.invalid", "M <no-reply@example.com>"
    sent = []
    monkeypatch.setattr(booking, "send_link_email", lambda *a: sent.append(a))
    person = people("p")
    ask(person)
    answer(donor, "accept", share=True)
    assert [(s[0], s[1]) for s in sent] == [("donor1@example.com", "blood_asked"), ("p@example.com", "blood_update")]
    words = "Karim|Abdul|Salma|1711|1812|O\\+|Narayanganj|Hospital|Surgery"
    assert not re.search(words, str(sent) + "".join(sum((list(mailer._TEXT[s[1], "bn"]) for s in sent), [])))
    assert not re.search(words, str([r for r in log() if re.match("donor|blood", r[0])]))


# --- Leaving, forgetting, downloading ---
def test_download_has_own_data_only(donors, people):
    donor, = donors()
    person = people("p")
    ask(person)
    answer(donor, "accept", share=True)
    mine, theirs = donor.get("/api/account/export"), person.get("/api/account/export")
    assert mine.json()["donor_profile"]["phone"] == "+8801711000001" and mine.json()["donor_answers"][0]["answer"] == "accepted"
    assert "1812345678" not in mine.text and "Salma" not in mine.text
    assert theirs.json()["donor_requests"][0]["contact_name"] == "Salma Private" and "1711000001" not in theirs.text


def test_requester_deletes_the_account(donors, people):
    donor, = donors()
    person = people("p")
    ask(person)
    answer(donor, "accept", share=True)
    assert person.post("/api/account/delete", json=dict(password=PASSWORD)).status_code == 200
    assert news(donor)[0] == "blood_request_closed" and donor.get("/api/donor").json()["asks"] == []
    assert sql("SELECT count(*) FROM donor_requests") == [(0,)]


def test_cleaning_up(donors, people):
    from app.database import SessionLocal

    def clean():
        with SessionLocal() as db:
            blood.clean_up(db)

    donor, other = donors(2)
    person = people("p")
    ask(person)
    answer(other, "decline", never_again=True)
    clean()
    assert sql("SELECT contact_phone FROM donor_requests") == [("+8801812345678",)]
    sql("UPDATE donor_requests SET needed_on = needed_on - 10")
    clean()
    assert sql("SELECT status FROM donor_requests") == [("expired",)] and news(person) == ["blood_request_expired"]
    sql("UPDATE donor_requests SET closed_at = now() - interval '31 days'")
    clean()
    assert sql("SELECT contact_name, contact_phone, note FROM donor_requests") == [(None, None, None)]
    sql("UPDATE donor_requests SET closed_at = now() - interval '91 days'")
    clean()
    assert sql("SELECT status FROM donor_contacts") == [("declined",)]  # "never again" is remembered
    sql("UPDATE donor_profiles SET confirmed_at = now() - interval '181 days' WHERE user_id = %s", donor.id)
    clean(), clean()
    assert news(donor).count("donor_confirm") == 1
    sql("UPDATE donor_profiles SET confirmed_at = now() - interval '366 days' WHERE user_id = %s", donor.id)
    clean()
    assert sql("SELECT count(*) FROM donor_profiles") == [(1,)]


# --- The database's own rules ---
def test_database_rules(service, people):
    a, b = people("a"), people("b")
    row = ("INSERT INTO donor_requests (requester_id, blood_group, units, hospital, division, district, needed_on, relation, "
           "contact_name, contact_phone, consent_at) VALUES (%s, 'O+', 1, 'H', 'D', 'D', now(), 'self', 'N', %s, now())")
    sql(row, a.id, "+8801")
    for who, phone in ((a, "+8802"), (b, "+8801")):
        with pytest.raises(psycopg.errors.UniqueViolation):
            sql(row, who.id, phone)
    with pytest.raises(psycopg.errors.CheckViolation):
        sql(row, b.id, None)
    with pytest.raises(psycopg.errors.NotNullViolation):
        sql("INSERT INTO donor_profiles (user_id, full_name, phone, date_of_birth, shown_name, blood_group, division, district, confirmed_at) "
            "VALUES (%s, 'F', '1', now(), 'S', 'O+', 'D', 'D', now())", a.id)


def test_migration_keeps_everything_and_runs_twice():
    from conftest import DB_DIR

    name = "medinexa_pytest_006"
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    files = [DB_DIR / "schema.sql", *sorted(p for p in (DB_DIR / "migrations").glob("0*.sql") if "rollback" not in p.name and p.name < "007")]
    with psycopg.connect(url, autocommit=True) as conn:
        for file in files[:-1]:
            conn.execute(file.read_text())
        conn.execute("INSERT INTO users (full_name, email, password_hash) VALUES ('P', 'p@x.y', 'h')")
        conn.execute("INSERT INTO blood_requests (patient_id, blood_group, hospital) VALUES (1, 'O+', 'Private demo')")
        before = conn.execute("SELECT * FROM blood_requests").fetchall()
        for _ in range(2):
            conn.execute(files[-1].read_text())
        assert conn.execute("SELECT * FROM blood_requests").fetchall() == before
        assert conn.execute("SELECT (SELECT count(*) FROM donor_requests) + (SELECT count(*) FROM donor_profiles)").fetchone() == (0,)
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


def test_many_requests_at_once_do_not_flood_one_donor(donors, people):
    donors()
    crowd = [people(f"p{n}") for n in range(8)]
    codes = together(*[lambda c=c, n=n: c.post("/api/blood/requests", json=need(contact_phone=f"0181234560{n}"))
                       for n, c in enumerate(crowd)])
    assert codes == [201] * 8 and sql("SELECT count(*) FROM donor_contacts") == [(3,)]
