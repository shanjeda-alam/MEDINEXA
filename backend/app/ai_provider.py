"""One door to the AI company: Groq, or any OpenAI-compatible service set in the environment.

Every AI feature calls complete(). Errors are raised as the groq library's own error types, which
the callers already turn into plain words for patients. The key, the question and the answer are
never written to a log: only the HTTP status and the provider's short error code are.
"""

import asyncio
import json
import logging
import re

import httpx
from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, RateLimitError

from app.config import settings

logger = logging.getLogger("medinexa.ai")
MAX_ANSWER = 200_000  # characters: a broken service must not fill the memory
# Our own name. A service that only admits other programs refuses it, and we report that instead of pretending to be one.
USER_AGENT = "MedinexaAI/1.0"


def error_code(body: object) -> str:
    """The short code only. A message could repeat the question or the key."""
    error = body.get("error") if isinstance(body, dict) else None
    error = error if isinstance(error, dict) else body if isinstance(body, dict) else {}
    for name in ("code", "type"):
        value = error.get(name)
        if isinstance(value, str) and re.fullmatch(r"[\w.\-]{1,60}", value):
            return value
    return "no_code"


def _status_error(response: httpx.Response, body: object) -> APIStatusError:
    code = error_code(body)
    logger.error("AI provider returned HTTP %s, code %s, model %s", response.status_code, code, settings.ai_model)
    kind = {401: AuthenticationError, 429: RateLimitError}.get(response.status_code, APIStatusError)
    return kind(f"HTTP {response.status_code} {code}", response=response, body={"code": code})


def _broken(response: httpx.Response, code: str) -> APIStatusError:
    """A stream that ends with an error, or too early. Half a medical answer is never shown."""
    logger.error("AI provider stream failed: %s, model %s", code, settings.ai_model)
    return APIStatusError(f"stream {code}", response=httpx.Response(502, request=response.request), body={"code": code})


def _for_responses(messages: list[dict], model: str, max_tokens: int, as_json: bool) -> dict:
    """The OpenAI Responses format. Sampling settings are left out: reasoning models refuse them."""
    turns = []
    for m in messages:
        if m["role"] == "system":
            continue
        said = "output_text" if m["role"] == "assistant" else "input_text"
        parts = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        turns.append({"type": "message", "role": m["role"], "content": [
            {"type": "input_image", "image_url": p["image_url"]["url"]} if p["type"] == "image_url"
            else {"type": said, "text": p["text"]} for p in parts]})
    body = {
        "model": model, "stream": True, "store": False, "input": turns,
        "instructions": "\n\n".join(m["content"] for m in messages if m["role"] == "system"),
        # Thinking counts too, so a reasoning model needs room before it writes.
        "max_output_tokens": max_tokens + 4000,
    }
    if as_json:
        body["text"] = {"format": {"type": "json_object"}}
        turns[-1]["content"].append({"type": "input_text", "text": "Answer with one JSON object only."})
    return body


def _for_chat(messages: list[dict], model: str, max_tokens: int, as_json: bool) -> dict:
    body = {"model": model, "stream": True, "messages": messages, "max_completion_tokens": max_tokens + 4000}
    return body | ({"response_format": {"type": "json_object"}} if as_json else {})


async def _read_stream(response: httpx.Response, chat: bool) -> str:
    text, size, finished = [], 0, False
    async for line in response.aiter_lines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            event = json.loads(data)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if event.get("error") or kind in ("error", "response.failed"):
            inner = event.get("response")
            raise _broken(response, error_code(inner if isinstance(inner, dict) else event))
        piece = None
        if chat:
            choice = (event.get("choices") or [{}])[0]
            piece = (choice.get("delta") or {}).get("content")
            if choice.get("finish_reason"):
                finished = choice["finish_reason"] == "stop"
        elif kind == "response.output_text.delta":
            piece = event.get("delta")
        elif kind == "response.completed":
            finished = True
            break
        elif kind == "response.incomplete":
            break
        if isinstance(piece, str):
            text.append(piece)
            size += len(piece)
            if size > MAX_ANSWER:
                raise _broken(response, "too_long")
    if not finished:
        raise _broken(response, "incomplete")
    return "".join(text).strip()


async def _ask_once(body: dict, seconds: float) -> str:
    chat = settings.AI_API_FORMAT == "chat"
    url = f"{settings.AI_BASE_URL}/{'chat/completions' if chat else 'responses'}"
    headers = {"Authorization": f"Bearer {settings.AI_API_KEY}", "User-Agent": USER_AGENT, "Accept": "text/event-stream"}
    request = httpx.Request("POST", url)
    try:
        async with asyncio.timeout(seconds), httpx.AsyncClient(timeout=httpx.Timeout(seconds, connect=8.0)) as client:
            async with client.stream("POST", url, json=body, headers=headers) as response:
                if response.status_code != 200:
                    raw = (await response.aread())[:20_000]
                    try:
                        answer = json.loads(raw)
                    except ValueError:
                        answer = {}
                    raise _status_error(response, answer)
                return await _read_stream(response, chat)
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise APITimeoutError(request=request) from exc
    except httpx.HTTPError as exc:
        logger.error("AI provider: %s", type(exc).__name__)
        raise APIConnectionError(request=request) from None


async def complete(messages: list[dict], model: str, max_tokens: int, seconds: float, as_json: bool = False) -> str:
    """One question to the OpenAI-compatible provider. One repeat, only for a fault on its side."""
    build = _for_chat if settings.AI_API_FORMAT == "chat" else _for_responses
    body = build(messages, model, max_tokens, as_json)
    try:
        text = await _ask_once(body, seconds)
    except APIStatusError as exc:
        if exc.response.status_code not in (500, 502, 503, 504):
            raise
        await asyncio.sleep(1)
        text = await _ask_once(body, seconds)
    if as_json:  # some models put the object in a code block
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return text


async def list_models() -> list[str]:
    """The provider's own list, so that nobody has to guess a name."""
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(
            f"{settings.AI_BASE_URL}/models",
            headers={"Authorization": f"Bearer {settings.AI_API_KEY}", "User-Agent": USER_AGENT})
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code != 200:
        raise _status_error(response, body)
    items = body.get("data") if isinstance(body, dict) else None
    return sorted(m["id"] for m in items or [] if isinstance(m, dict) and isinstance(m.get("id"), str))
