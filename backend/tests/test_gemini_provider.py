"""Google Gemini's Interactions API, against a real local HTTP server with answers in the documented shape. Not a test of Google itself."""

import http.server
import json
import logging
import threading

import pytest

from app import ai_service, gemini_provider
from app.config import Settings, settings

KEY = "AQ.unit-test-google-key-0123456789"


def answer(text, status="completed"):
    return {"id": "x", "status": status, "steps": [
        {"type": "thought", "signature": "s", "summary": [{"type": "text", "text": "private thinking"}]},
        {"type": "model_output", "content": [{"type": "text", "text": text}]}]}


def refusal(code, status, reason=None, message=f"problem with {KEY}: headache"):
    return {"error": {"code": code, "status": status, "message": message, "details": [{"reason": reason}] if reason else []}}


@pytest.fixture
def google(monkeypatch):
    seen, answers = [], []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body):
            body = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            seen.append((self.path, dict(self.headers), None))
            self.reply(200, {"models": [{"name": "models/gemini-4-hydrogen"}, {"name": "models/another"}]})

        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["content-length"])))))
            self.reply(*answers.pop(0))

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, value in dict(AI_PROVIDER="google_gemini", GOOGLE_GEMINI_API_KEY=KEY, GOOGLE_GEMINI_MODEL="gemini-4-hydrogen",
                            GOOGLE_GEMINI_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1beta").items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(gemini_provider.asyncio, "sleep", lambda *_: _nothing())
    yield seen, answers
    server.shutdown()


async def _nothing():
    return None


def chat(client, message="What helps a mild headache?", language="en"):
    return client.post("/api/chat", json={"message": message, "language": language})


def test_request_is_googles_own_format(patient, google):
    seen, answers = google
    answers += [(200, answer("Rest and water.")), (200, answer("Yes."))]
    reply = chat(patient)
    assert reply.json()["assistant_message"]["message"] == "Rest and water." and "private thinking" not in reply.text
    path, headers, body = seen[0]
    assert path == "/v1beta/interactions" and headers["x-goog-api-key"] == KEY and "Authorization" not in headers and KEY not in path
    assert body["model"] == "gemini-4-hydrogen" and body["store"] is False and "messages" not in body and "temperature" not in str(body["generation_config"])
    assert "Never write a prescription" in body["system_instruction"] and "response_format" not in body
    assert body["input"] == [{"type": "user_input", "content": [{"type": "text", "text": "What helps a mild headache?"}]}]
    chat(patient, "And tea?")
    assert [s["type"] for s in seen[1][2]["input"]] == ["user_input", "model_output", "user_input"]


@pytest.mark.parametrize("status, body, shown", [
    (400, refusal(400, "INVALID_ARGUMENT", "API_KEY_INVALID"), 503), (403, refusal(403, "PERMISSION_DENIED"), 502),
    (404, refusal(404, "NOT_FOUND"), 502), (429, refusal(429, "RESOURCE_EXHAUSTED"), 429), (503, refusal(503, "UNAVAILABLE"), 502),
    (500, b"<html>", 502), (200, answer("Half an ans", "incomplete"), 502), (200, answer("", "failed"), 502), (200, answer(""), 502), (200, b"broken", 502), (200, {}, 502)])
def test_failures_are_honest_and_say_nothing_secret(patient, google, caplog, status, body, shown):
    seen, answers = google
    answers += [(status, body)] * 2
    with caplog.at_level(logging.INFO):
        reply = chat(patient)
    assert reply.status_code == shown and len(seen) == (2 if status >= 500 or (status == 200 and body != answer("")) else 1)
    for secret in (KEY, "hydrogen", "NOT_FOUND", "Half an ans"):
        assert secret not in reply.text
    assert KEY not in caplog.text and "headache" not in caplog.text
    # The model asked for is the only one ever used.
    assert {s[2]["model"] for s in seen} == {"gemini-4-hydrogen"}


def test_pictures_and_json_have_an_enforced_shape(google):
    import asyncio
    seen, answers = google
    answers.append((200, answer('{"results": []}')))
    assert asyncio.run(ai_service.ask_for_json("rules", "question", 100, b"\xff\xd8", shape="lab_values")) == {"results": []}
    body = seen[0][2]
    assert body["input"][0]["content"][1] == {"type": "image", "mime_type": "image/jpeg", "data": "/9g="}
    form = body["response_format"]
    assert form["type"] == "text" and form["mime_type"] == "application/json" and form["schema"]["required"] == ["results"]


def test_models_and_true_name_for_consent(new_client, google):
    import asyncio
    assert asyncio.run(gemini_provider.list_models()) == ["another", "gemini-4-hydrogen"]
    options = new_client().get("/api/auth/options")
    assert options.json()["ai_provider"] == "Google Gemini" and KEY not in options.text


def test_emergency_advice_does_not_need_it(patient, google):
    google[1].append((403, {}))
    assert "999" in chat(patient, "severe chest pain").json()["assistant_message"]["message"]


def test_settings(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "google_gemini")
    monkeypatch.setenv("GOOGLE_GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GOOGLE_GEMINI_MODEL", "")
    ready = Settings()
    assert ready.ai_model == ready.ai_vision_model == "gemini-4-hydrogen" and ready.GOOGLE_GEMINI_BASE_URL.startswith("https://generativelanguage.googleapis.com")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "http://generativelanguage.googleapis.com/v1beta")
    with pytest.raises(RuntimeError) as error:
        Settings()
    assert KEY not in str(error.value)
