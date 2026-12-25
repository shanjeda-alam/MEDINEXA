"""The OpenAI-compatible provider, against a real local HTTP server that behaves like the published descriptions."""

import asyncio
import http.server
import json
import logging
import threading

import pytest

from app import ai_provider, ai_service
from app.config import Settings, settings

KEY = "sk-very-secret-provider-key"


def sse(*events) -> bytes:
    return b"".join(f"event: x\ndata: {json.dumps(e)}\n\n".encode() for e in events)


def words(text: str, end: str = "response.completed") -> bytes:
    middle = len(text) // 2
    return sse({"type": "response.created"}, *({"type": "response.output_text.delta", "delta": d} for d in (text[:middle], text[middle:])), {"type": end})


@pytest.fixture
def provider(monkeypatch):
    seen, answers = [], []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body, kind="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            seen.append((self.path, dict(self.headers), None))
            self.reply(200, json.dumps({"data": [{"id": "model-b"}, {"id": "model-a"}]}).encode())

        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["content-length"])))))
            status, body = answers.pop(0)
            self.reply(status, body if isinstance(body, bytes) else json.dumps(body).encode(), "text/event-stream" if status == 200 else "application/json")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, value in dict(AI_PROVIDER="openai_compatible", AI_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1", AI_API_KEY=KEY,
                            AI_MODEL="model-a", AI_VISION_MODEL="", AI_API_FORMAT="responses", AI_PROVIDER_NAME="Test Relay").items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(ai_provider.asyncio, "sleep", lambda *_: _nothing())
    yield seen, answers
    server.shutdown()


async def _nothing():
    return None


def chat(client, message="What helps a mild headache?"):
    return client.post("/api/chat", json={"message": message, "language": "en"})


def test_chat_uses_the_responses_format(patient, provider):
    seen, answers = provider
    answers.append((200, words("Rest and drink water.")))
    reply = chat(patient)
    assert reply.status_code == 200 and reply.json()["assistant_message"]["message"] == "Rest and drink water."
    path, headers, body = seen[0]
    assert path == "/v1/responses" and headers["Authorization"] == f"Bearer {KEY}"
    # It says who it is. Pretending to be another program would break the provider's own rule.
    assert headers["User-Agent"] == "MedinexaAI/1.0"
    assert body["model"] == "model-a" and body["stream"] is True and body["store"] is False and "temperature" not in body
    assert "Never write a prescription" in body["instructions"] and body["input"][-1]["content"][0] == {"type": "input_text", "text": "What helps a mild headache?"}
    # Earlier turns keep their speaker.
    answers.append((200, words("Yes.")))
    chat(patient, "And tea?")
    assert [(m["role"], m["content"][0]["type"]) for m in seen[1][2]["input"]] == [("user", "input_text"), ("assistant", "output_text"), ("user", "input_text")]


def test_chat_completions_format(patient, provider, monkeypatch):
    seen, answers = provider
    monkeypatch.setattr(settings, "AI_API_FORMAT", "chat")
    answers.append((200, sse({"choices": [{"delta": {"content": "Rest "}}]}, {"choices": [{"delta": {"content": "well."}}]},
                             {"choices": [{"delta": {}, "finish_reason": "stop"}]}, {"choices": [], "usage": {}}) + b"data: [DONE]\n\n"))
    assert chat(patient).json()["assistant_message"]["message"] == "Rest well." and seen[0][0] == "/v1/chat/completions"


@pytest.mark.parametrize("status, body, shown", [
    (401, {"error": {"code": "invalid_api_key"}}, 503), (403, {"error": {"code": "client_not_allowed"}}, 502),
    (402, {"error": {"code": "budget_exhausted"}}, 502), (429, {"error": {"code": "rate_limit"}}, 429), (400, {"error": {"code": "chat_completions_disabled"}}, 502),
    (404, b"<html>nothing</html>", 502), (200, words("Half an ans", "response.incomplete"), 502), (200, sse({"type": "response.output_text.delta", "delta": "cut"}), 502),
    (200, sse({"type": "response.failed", "response": {"error": {"code": "server_error"}}}), 502), (200, b"", 502)])
def test_failures_are_honest_and_say_nothing_secret(patient, provider, caplog, status, body, shown):
    seen, answers = provider
    if isinstance(body, dict):
        body["error"]["message"] = f"bad key {KEY} for: What helps a mild headache?"
    answers += [(status, body)] * 2
    with caplog.at_level(logging.INFO):
        reply = chat(patient)
    assert reply.status_code == shown
    for secret in (KEY, "client_not_allowed", "model-a", "127.0.0.1"):
        assert secret not in reply.text
    assert KEY not in caplog.text and "headache" not in caplog.text and "Half an ans" not in reply.text
    assert "AI provider" in caplog.text


def test_one_repeat_for_a_fault_on_their_side_only(patient, provider):
    seen, answers = provider
    answers += [(503, {"error": {"code": "no_channel"}}), (200, words("Fine now."))]
    assert chat(patient).json()["assistant_message"]["message"] == "Fine now." and len(seen) == 2
    answers.append((403, {}))
    assert chat(patient).status_code == 502 and len(seen) == 3


def test_emergency_advice_does_not_need_it(patient, provider):
    provider[1].append((403, {}))
    reply = chat(patient, "severe chest pain")
    assert reply.status_code == 200 and "999" in reply.json()["assistant_message"]["message"]


def test_json_and_pictures(provider):
    seen, answers = provider
    answers.append((200, words('```json\n{"a": 1}\n```')))
    assert asyncio.run(ai_service.ask_for_json("rules", "question", 100)) == {"a": 1}
    assert seen[0][2]["text"] == {"format": {"type": "json_object"}} and "JSON" in seen[0][2]["input"][-1]["content"][-1]["text"]
    # Without a model that can see, no picture leaves the server.
    with pytest.raises(ai_service.AIServiceError):
        asyncio.run(ai_service.ask_for_json("rules", "question", 100, b"\xff\xd8"))
    assert len(seen) == 1
    settings.AI_VISION_MODEL = "model-b"
    answers.append((200, words("{}")))
    asyncio.run(ai_service.ask_for_json("rules", "question", 100, b"\xff\xd8"))
    assert seen[1][2]["model"] == "model-b" and seen[1][2]["input"][0]["content"][1]["image_url"].startswith("data:image/jpeg;base64,")


def test_model_list_and_name_for_consent(new_client, provider):
    assert asyncio.run(ai_provider.list_models()) == ["model-a", "model-b"]
    answer = new_client().get("/api/auth/options")
    assert answer.json()["ai_provider"] == "Test Relay" and KEY not in answer.text and "/v1" not in answer.text


@pytest.mark.parametrize("change", [
    dict(AI_PROVIDER="other"), dict(AI_BASE_URL=""), dict(AI_BASE_URL="http://api.example.com"), dict(AI_BASE_URL="https://u:p@api.example.com"),
    dict(AI_API_FORMAT="x"), dict(AI_PROVIDER_NAME="")])
def test_wrong_settings_stop_the_start(monkeypatch, change):
    good = dict(AI_PROVIDER="openai_compatible", AI_BASE_URL="https://api.example.com/", AI_API_FORMAT="responses", AI_PROVIDER_NAME="Relay", AI_API_KEY=KEY, AI_MODEL="m")
    for name, value in good.items():
        monkeypatch.setenv(name, value)
    assert Settings().AI_BASE_URL == "https://api.example.com/v1"
    for name, value in change.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError) as error:
        Settings()
    assert KEY not in str(error.value)
