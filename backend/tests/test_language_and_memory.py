"""Replies follow the chosen language, and the assistant remembers only this patient's recent chat."""

import re

import psycopg
import pytest

from app import ai_service as ai
from app.safety import MEDICAL, SELF_HARM, emergency_guidance
from conftest import TEST_URL, register

BANGLA = re.compile("[\u0980-\u09ff]")


def ask(client, message, language="en"):
    response = client.post("/api/chat", json=dict(message=message, language=language))
    assert response.status_code == 200, response.text
    return response.json()["assistant_message"]["message"]


@pytest.fixture
def groq(monkeypatch):
    """Records what would be sent to the AI provider."""
    from app.config import settings

    settings.GROQ_API_KEY = "gsk_" + "t" * 40
    calls = []

    class Fake:
        def __init__(self, **_):
            self.chat = self
            self.completions = self

        async def create(self, **kwargs):
            calls.append(kwargs["messages"])
            from types import SimpleNamespace as N
            return N(choices=[N(message=N(content="ok answer"))])

    monkeypatch.setattr(ai, "AsyncGroq", Fake)
    return calls


@pytest.mark.parametrize("message", ["Find a cardiologist in Dhaka", "I need O+ blood donor in Dhaka",
                                     "How do I upload an image for analysis?"])
def test_directory_replies_in_both_languages(patient, message):
    english = [line for line in ask(patient, message).splitlines() if not line.startswith("- ")]
    assert not BANGLA.search("\n".join(english))
    reply = ask(patient, message, "bn")
    assert BANGLA.search(reply)
    # Names and addresses stay as listed; the sentences around them must not be English.
    assert not re.search(r"\b(Found|Demo only|Note|You can|records?|Hospitals in)\b", reply)


def test_unknown_language_is_refused(patient):
    assert patient.post("/api/chat", json=dict(message="hi", language="fr")).status_code == 422


@pytest.mark.parametrize("kind", [MEDICAL, SELF_HARM])
def test_emergency_guidance_reaches_the_reader(kind):
    assert not BANGLA.search(emergency_guidance(kind, "severe chest pain", "en"))
    both = emergency_guidance(kind, "বুকে প্রচণ্ড ব্যথা", "en")
    assert BANGLA.search(both) and "999" in both
    assert BANGLA.search(emergency_guidance(kind, "severe chest pain", "bn"))


def test_ai_is_told_the_language_and_gets_recent_turns(patient, groq):
    ask(patient, "What is a healthy breakfast?")
    ask(patient, "And for lunch?", "bn")
    assert "only in clear, simple English" in groq[0][0]["content"]
    assert "only in clear, simple Bangla" in groq[1][0]["content"]
    assert [m["content"] for m in groq[1][1:]] == ["What is a healthy breakfast?", "ok answer", "And for lunch?"]


def test_memory_is_private_limited_and_clearable(new_client, groq):
    a, b = new_client(), new_client()
    register(a, "a@example.com"), register(b, "b@example.com")
    ask(a, "secret question of patient A")
    ask(b, "What is a healthy breakfast?")
    assert "secret question" not in str(groq[-1])
    for i in range(8):
        ask(a, f"question number {i} " + "x" * 1500)
    assert len(groq[-1]) == 12 and all(len(m["content"]) <= 700 for m in groq[-1][1:-1])
    a.delete("/api/chat/history")
    ask(a, "fresh start please")
    assert len(groq[-1]) == 2


def test_old_conversation_is_not_sent(patient, groq):
    ask(patient, "What is a healthy breakfast?")
    with psycopg.connect(TEST_URL, autocommit=True) as conn:
        conn.execute("UPDATE chat_history SET created_at = created_at - interval '1 day'")
    ask(patient, "And for lunch?")
    assert len(groq[-1]) == 2
