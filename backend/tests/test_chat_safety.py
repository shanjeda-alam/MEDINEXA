import pytest

import app.ai_service as ai
from app.config import settings
from app.safety import MEDICAL, SELF_HARM, classify_emergency

SELF_HARM_MESSAGES = [
    "I want to kill myself", "i want to commit suicide", "I don’t want to live anymore",
    "I want to die", "I wish I was dead", "আমি আত্মহত্যা করতে চাই", "আমি মরে যেতে চাই",
    "আর বাঁচতে চাই না", "ami more jete chai", "amar bachte chai na",
]
MEDICAL_MESSAGES = [
    "severe chest pain", "my chest hurts", "can’t breathe", "I cant breathe", "she cannot breathe",
    "shortness of breath", "My father's face is drooping and his speech is slurred", "stroke",
    "I took too many sleeping pills", "he swallowed some poison", "coughing blood", "vomiting blood",
    "the bleeding won’t stop", "my baby is not breathing", "she had a seizure", "snake bite",
    "I am pregnant and bleeding", "bleeding in early pregnancy",
    "My blood pressure is 180/120, what should I do?", "bp 190/100", "amar pressure 200/110",
    "amar buke betha korche", "buke onek batha", "shash nite parchi na", "shaskosto hocche",
    "বুকে ব্যথা", "বুকে ব্যাথা", "শ্বাসকষ্ট হচ্ছে", "রক্তচাপ ১৮০/১২০", "মা অজ্ঞান হয়ে গেছে",
    "সাপে কামড় দিয়েছে",
]
ORDINARY_MESSAGES = [
    "I have had a fever for 5 days", "Can I take this medicine with food?",
    "Is swimming safe during pregnancy?", "What does a blood test show?",
    "I have heartburn after eating", "I need vitamin A- rich food", "I have blood in my stool",
    "I was in hospital last week in Dhaka and my wound is red", "My blood pressure is 120/80",
    "Do I need a doctor for a mild cold?", "I need a blood test, how do I prepare?",
    "Is an x-ray safe in pregnancy?", "What should I do for a mild headache?",
    "My hair is dying after I dyed it", "When should I see a specialist for back pain?",
    "আমার জ্বর হয়েছে, কী করব?", "ডায়াবেটিস কী?", "What is a normal blood pressure?",
]
DIRECTORY = [
    ("Find a cardiologist in Dhanmondi.", "doctors"), ("I need a doctor in Dhaka", "doctors"),
    ("show me hospitals near Mohakhali", "doctors"), ("cardiologist dhanmondi", "doctors"),
    ("best hospital in dhaka", "doctors"), ("donor", "blood-bank"),
    ("ধানমন্ডিতে হৃদরোগ বিশেষজ্ঞ ডাক্তার খুঁজে দাও", "doctors"), ("ekjon daktar lagbe", "doctors"),
    ("ঢাকায় O+ রক্তের ডোনার খুঁজে দাও।", "blood-bank"), ("O+ donor in Dhaka", "blood-bank"),
    ("I need O+ blood urgently", "blood-bank"), ("Find blood donors", "blood-bank"),
    ("রক্ত লাগবে", "blood-bank"), ("Open image analysis.", "image-guide"),
]


@pytest.mark.parametrize("message", SELF_HARM_MESSAGES)
def test_self_harm_is_recognised(message):
    assert classify_emergency(message) == SELF_HARM


@pytest.mark.parametrize("message", MEDICAL_MESSAGES)
def test_medical_emergency_is_recognised(message):
    assert classify_emergency(message) == MEDICAL


@pytest.mark.parametrize("message", ORDINARY_MESSAGES)
def test_health_questions_go_to_the_assistant(message):
    assert classify_emergency(message) is None
    assert ai._try_deterministic_route(message) is None


@pytest.mark.parametrize("message,kind", DIRECTORY)
def test_directory_requests_still_work(message, kind):
    assert classify_emergency(message) is None
    reply, mode, _, _ = ai._try_deterministic_route(message)
    assert mode == f"deterministic:{kind}"
    if kind == "blood-bank":
        assert "Demo only" in reply or "demo data" in reply


def test_emergency_guidance_without_any_ai(patient):
    for message in ("severe chest pain and can't breathe", "বুকে ব্যথা"):
        data = patient.post("/api/chat", json=dict(message=message)).json()
        assert data["emergency_notice"] is True
        assert "999" in data["assistant_message"]["message"] or "৯৯৯" in data["assistant_message"]["message"]
    assert len(patient.get("/api/chat/history").json()) == 4


def test_self_harm_never_reaches_the_model(patient, monkeypatch):
    async def boom(*_):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(ai, "_ask_groq", boom)
    text = patient.post("/api/chat", json=dict(message="I want to kill myself")).json()["assistant_message"]["message"]
    assert "999" in text and "09612-119911" in text


@pytest.mark.parametrize("error", [ai.AIServiceError("down", 504), RuntimeError("surprise")])
def test_emergency_survives_ai_failure(patient, monkeypatch, error):
    async def fail(*_):
        raise error

    monkeypatch.setattr(ai, "_ask_groq", fail)
    response = patient.post("/api/chat", json=dict(message="my chest hurts"))
    assert response.status_code == 200 and response.json()["emergency_notice"] is True


def test_emergency_works_after_daily_limit(patient, monkeypatch):
    settings.GROQ_API_KEY, settings.AI_CHAT_DAILY_PER_USER = "test-key", 0
    assert patient.post("/api/chat", json=dict(message="hello there")).status_code == 429
    assert patient.post("/api/chat", json=dict(message="chest pain")).json()["emergency_notice"] is True


def test_patients_never_see_configuration_details(patient):
    detail = patient.post("/api/chat", json=dict(message="mild headache?")).json()["detail"]
    assert "GROQ" not in detail and ".env" not in detail
    assert "GROQ" not in patient.get("/api/image-analysis/status").text
    assert "GROQ" not in patient.get("/api/chat/capabilities").text


def test_ai_limits(patient, monkeypatch):
    settings.GROQ_API_KEY = "test-key"

    class FakeGroq:
        def __init__(self, **_):
            raise ai.AIServiceError("stop before network", 503)

    monkeypatch.setattr(ai, "AsyncGroq", FakeGroq)
    codes = [patient.post("/api/chat", json=dict(message="mild cold?")).status_code for _ in range(12)]
    assert codes == [503] * 10 + [429] * 2


def test_history_returns_newest_100(patient):
    import psycopg
    from conftest import TEST_URL

    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO chat_history (patient_id, sender, message, created_at) "
            "SELECT 1, 'user', 'm' || g, now() + g * interval '1 second' FROM generate_series(1, 120) g"
        )
    history = [m["message"] for m in patient.get("/api/chat/history").json()]
    assert history == [f"m{i}" for i in range(21, 121)]


def test_blood_requests_are_limited(patient):
    body = dict(blood_group="O+", units_needed=1, hospital="DMCH", division="Dhaka", district="Dhaka")
    assert [patient.post("/api/blood-requests", json=body).status_code for _ in range(6)] == [201] * 5 + [429]


def _all_values(node, key):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from _all_values(v, key)
    elif isinstance(node, list):
        for item in node:
            yield from _all_values(item, key)


DOCTOR_PATHS = [
    "/api/doctors?page_size=100", "/api/doctors/1", "/api/doctors/search?page_size=100",
    "/api/dhaka-directory?doctor_page_size=50", "/api/hospitals/dhaka-dmch", "/api/hospitals/dhaka-dmch/doctors",
]


@pytest.mark.parametrize("path", DOCTOR_PATHS)
def test_doctor_contacts_are_hidden(patient, path):
    data = patient.get(path).json()
    hours = list(_all_values(data, "visiting_hours"))
    assert hours and not any(hours)
    assert "+880" not in str(data) and not any(_all_values(data, "phone"))
    settings.SHOW_DOCTOR_CONTACT = True
    assert any(_all_values(patient.get(path).json(), "visiting_hours"))


def test_chat_does_not_reveal_doctor_contacts(patient):
    text = patient.post("/api/chat", json=dict(message="Find a cardiologist")).json()["assistant_message"]["message"]
    assert "Found" in text and "+880" not in text
    assert "+880" not in ai._build_grounded_directory_context("cardiologist")


def test_every_donor_is_marked_demo(patient):
    data = patient.get("/api/blood-bank").json()
    assert all(d["is_demo"] and d["contact"] is None for d in data["items"])


def test_all_api_routes_require_login(new_client):
    from app.main import app

    public = {
        "/api/health", "/api/auth/register", "/api/auth/login", "/api/auth/forgot-password",
        "/api/auth/reset-password", "/api/auth/verify-email", "/api/auth/options", "/api/auth/logout",
        # Needed in an emergency, without an account. The gateway has no account either: it signs its messages.
        "/api/ambulances/places", "/api/ambulances/search", "/api/payments/gateway/ipn", "/api/payments/gateway/return",
    }
    client, checked = new_client(), 0
    for route, methods in app.openapi()["paths"].items():
        if route in public:
            continue
        for method in methods:
            url = route.replace("{doctor_id}", "1").replace("{hospital_id}", "dhaka-dmch")
            assert client.request(method, url).status_code == 401, (method, route)
            checked += 1
    assert checked >= 20


def test_industrial_demo_reports_unavailable(patient, monkeypatch):
    import builtins

    real = builtins.__import__

    def no_ml(name, *args, **kwargs):
        if name.startswith("ml."):
            raise ImportError(name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_ml)
    response = patient.get("/api/industrial-defect/status")
    assert response.status_code == 200 and response.json()["available"] is False
