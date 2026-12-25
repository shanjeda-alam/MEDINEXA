"""Google Gemini through its Interactions API (POST /v1beta/interactions). Not an OpenAI-compatible request.

Reference: https://ai.google.dev/gemini-api/docs/interactions and /docs/text-generation, /docs/structured-output.
Errors become the same types that the callers already know. Key, question and answer are never logged.
"""

import asyncio
import logging

import httpx
from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, RateLimitError

from app.config import settings

logger = logging.getLogger("medinexa.ai")
MAX_ANSWER = 200_000


def error_code(body: object) -> str:
    """Google's short reason, such as API_KEY_INVALID or NOT_FOUND. Never its message."""
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return "no_code"
    details = error.get("details")
    reasons = [d.get("reason") for d in details if isinstance(d, dict)] if isinstance(details, list) else []
    for value in (*reasons, error.get("status"), error.get("code")):
        if isinstance(value, str) and 0 < len(value) <= 60 and value.replace("_", "").replace("-", "").replace(".", "").isalnum():
            return value
    return "no_code"


def _status_error(response: httpx.Response, body: object) -> APIStatusError:
    code = error_code(body)
    logger.error("Google Gemini returned HTTP %s, code %s, model %s", response.status_code, code, settings.GOOGLE_GEMINI_MODEL)
    kind = {401: AuthenticationError, 429: RateLimitError}.get(response.status_code, APIStatusError)
    if code in ("API_KEY_INVALID", "UNAUTHENTICATED"):  # Google answers 400 for a wrong key
        kind = AuthenticationError
    error = body.get("error") if isinstance(body, dict) else None
    said = str(error.get("message") or "") if isinstance(error, dict) else ""
    if settings.GOOGLE_GEMINI_API_KEY:
        said = said.replace(settings.GOOGLE_GEMINI_API_KEY, "[key]")
    # `message` is only for check_ai.py, on the owner's own screen.
    return kind(f"HTTP {response.status_code} {code}", response=response, body={"code": code, "message": said[:300]})


def _bad_answer(response: httpx.Response, code: str) -> APIStatusError:
    logger.error("Google Gemini gave no complete answer: %s, model %s", code, settings.GOOGLE_GEMINI_MODEL)
    return APIStatusError(f"answer {code}", response=httpx.Response(502, request=response.request), body={"code": code})


def request_body(messages: list[dict], model: str, max_tokens: int, schema: dict | None, as_json: bool) -> dict:
    steps = []
    for m in messages:
        if m["role"] == "system":
            continue
        parts = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        content = []
        for p in parts:
            if p["type"] == "image_url":
                head, data = p["image_url"]["url"].split(";base64,", 1)
                content.append({"type": "image", "mime_type": head.removeprefix("data:"), "data": data})
            else:
                content.append({"type": "text", "text": p["text"]})
        steps.append({"type": "model_output" if m["role"] == "assistant" else "user_input", "content": content})
    body = {
        "model": model,
        "input": steps,
        "system_instruction": "\n\n".join(m["content"] for m in messages if m["role"] == "system"),
        # Google keeps interactions by default. Health questions are not left there.
        "store": False,
        # Thinking counts too. No temperature: Gemini 4 ignores it.
        "generation_config": {"max_output_tokens": max_tokens + 4000, "thinking_level": "low"},
    }
    if as_json:
        body["response_format"] = {"type": "text", "mime_type": "application/json", "schema": schema or {"type": "object"}}
    return body


def read_answer(response: httpx.Response, body: object) -> str:
    """Only a completed interaction counts. Half a medical answer is never shown, and neither are thoughts."""
    if not isinstance(body, dict):
        raise _bad_answer(response, "not_json")
    if body.get("status") != "completed":
        raise _bad_answer(response, str(body.get("status"))[:30] if isinstance(body.get("status"), str) else "no_status")
    text = "".join(
        part["text"] for step in body.get("steps") or [] if isinstance(step, dict) and step.get("type") == "model_output"
        for part in step.get("content") or [] if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str))
    if len(text) > MAX_ANSWER:
        raise _bad_answer(response, "too_long")
    return text.strip()


async def _send(method: str, path: str, seconds: float, body: dict | None = None, key: str | None = None) -> tuple[httpx.Response, object]:
    url = f"{settings.GOOGLE_GEMINI_BASE_URL}/{path}"
    request = httpx.Request(method, url)
    try:
        async with asyncio.timeout(seconds), httpx.AsyncClient(timeout=httpx.Timeout(seconds, connect=min(8.0, seconds))) as client:
            # The key goes in a header, never in the address, where servers would write it down.
            response = await client.request(method, url, json=body, headers={"x-goog-api-key": key or settings.GOOGLE_GEMINI_API_KEY})
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise APITimeoutError(request=request) from exc
    except httpx.HTTPError as exc:
        logger.error("Google Gemini: %s", type(exc).__name__)
        raise APIConnectionError(request=request) from None
    try:
        answer = response.json()
    except ValueError:
        answer = None
    if response.status_code != 200:
        raise _status_error(response, answer)
    return response, answer


async def complete(messages: list[dict], model: str, max_tokens: int, seconds: float, as_json: bool = False,
                   schema: dict | None = None, key: str | None = None) -> str:
    """One question. One repeat, only for a fault on Google's side."""
    body = request_body(messages, model, max_tokens, schema, as_json)
    try:
        return read_answer(*await _send("POST", "interactions", seconds, body, key))
    except APIStatusError as exc:
        if exc.response.status_code not in (500, 502, 503, 504):
            raise
    await asyncio.sleep(1)
    return read_answer(*await _send("POST", "interactions", seconds, body, key))


async def list_models() -> list[str]:
    _, body = await _send("GET", "models?pageSize=1000", 20)
    items = body.get("models") if isinstance(body, dict) else None
    return sorted(m["name"].removeprefix("models/") for m in items or [] if isinstance(m, dict) and isinstance(m.get("name"), str))
