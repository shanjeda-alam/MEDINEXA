"""Asks the configured AI provider for real, and prints what it really answered. Never prints the key.

  python check_ai.py            list the models, then ask one harmless question
  python check_ai.py --image    also send a small drawn test picture
  python check_ai.py --all      also run every AI feature of the website, in both languages, with made-up data

Each answer is compared with what is really in the question, so a stand-in with fixed answers fails.
"""

import argparse
import asyncio
import base64
import io
import re
import sys
import time

import httpx
from groq import APIError, APIStatusError, APITimeoutError, AsyncGroq
from PIL import Image, ImageDraw

from app import ai_provider, ai_service, gemini_provider, lab
from app.config import settings

HINTS = {
    "API_KEY_INVALID": "Make a new key in Google AI Studio and put it in .env.",
    "NOT_FOUND": "This model or address is not available to your key. No other model was used in its place.",
    "RESOURCE_EXHAUSTED": "The limit of your key is used up. Wait, or look at your quota in Google AI Studio.",
    "chat_completions_disabled": "Set AI_API_FORMAT=responses.",
    "client_not_allowed": "This provider admits only certain programs. Medinexa says its own name and does not pretend to be "
                          "another program. Ask the provider to allow your key for your own app, or use another provider.",
}


def explain(exc: Exception) -> str:
    if isinstance(exc, APIStatusError):
        code = ai_provider.error_code(exc.body)
        said = exc.body.get("message", "") if isinstance(exc.body, dict) else ""
        return f"HTTP {exc.response.status_code}, code {code}. {said} {HINTS.get(code, '')}".strip()
    return type(exc).__name__


async def ask(content, model: str) -> str:
    messages = [{"role": "system", "content": "Answer in one short sentence."}, {"role": "user", "content": content}]
    if settings.AI_PROVIDER == "google_gemini":
        return await gemini_provider.complete(messages, model, 200, 60)
    if settings.AI_PROVIDER == "openai_compatible":
        return await ai_provider.complete(messages, model, 200, 60)
    client = AsyncGroq(api_key=settings.GROQ_API_KEY, timeout=60, max_retries=0)
    answer = await client.chat.completions.create(model=model, messages=messages, max_completion_tokens=1000)
    return answer.choices[0].message.content or ""


def picture_of_a_circle() -> bytes:
    picture = Image.new("RGB", (320, 240), "white")
    ImageDraw.Draw(picture).ellipse((90, 50, 230, 190), fill="red")
    data = io.BytesIO()
    picture.save(data, "JPEG")
    return data.getvalue()


# Made up. No person belongs to it.
REPORT = """TEST LABORATORY - SAMPLE REPORT
Hemoglobin 9.1 g/dL 12.0 - 15.5
Platelet Count 250 x10^3/uL 150 - 400
"""


async def features() -> int:
    """The website's own functions, including their safety filters."""
    failed = 0

    async def run(name: str, work) -> None:
        nonlocal failed
        started = time.monotonic()
        try:
            good, shown = await work()
        except ai_service.AIServiceError as exc:
            cause = exc.__cause__
            good, shown = False, f"{explain(cause) if isinstance(cause, Exception) else ''} | patients read: {exc.message}"
            if exc.message == ai_service.NOT_A_MEDICAL_PHOTO:  # right: a drawn circle is not an injury
                good, shown = True, "the model saw that this is not a medical photo, so nothing was invented"
        failed |= not good
        print(f"{name}: {'OK' if good else 'FAILED'} in {time.monotonic() - started:.1f} s: {' '.join(shown.split())[:220]}")

    async def chat(language: str, question: str, expected: str):
        text = await ai_service._ask_groq(question, language=language)
        bangla = len(re.findall("[\u0980-\u09ff]", text)) > len(re.findall("[A-Za-z]", text))
        return bangla == (language == "bn") and bool(re.search(expected, text, re.I)), text

    async def photo(language: str):
        result = await ai_service.analyze_medical_image(picture_of_a_circle(), "image/jpeg", "", language)
        return True, result["summary"]

    async def reading():
        answer = await ai_service.ask_for_json(lab.READ_RULES, f"REPORT TEXT:\n{REPORT}", max_tokens=3000, shape="lab_values")
        rows = lab.clean_rows(answer.get("results"), REPORT)
        return {r["value"] for r in rows} == {"9.1", "250"}, ", ".join(f"{r['test']} {r['value']}" for r in rows) or "nothing was read"

    async def explaining(language: str):
        rows = [{"test": "Hemoglobin", "level": "low"}, {"test": "Platelet Count", "level": "within"}]
        question = '[{"n": 1, "test": "Hemoglobin", "compared_with_report_range": "low"}, {"n": 2, "test": "Platelet Count", "compared_with_report_range": "within"}]'
        answer = await ai_service.ask_for_json(f"{lab.EXPLAIN}\n{lab.EXPLAIN_RULES[language]}", question, max_tokens=3500, shape="lab_explanation")
        text = lab.clean_explanation(answer, rows, language)
        about = " ".join(t["about"] for t in text["tests"])
        return bool(about) and ai_service._contains_bengali(about) == (language == "bn"), about or "nothing safe was left"

    await run("Chat, English", lambda: chat("en", "Name one drink that helps against dehydration.", "water|saline|ORS|rehydration"))
    await run("Chat, Bangla", lambda: chat("bn", "পানিশূন্যতায় কোন পানীয় উপকারী? একটি বলুন।", "পানি|স্যালাইন"))
    if settings.ai_vision_model:
        await run("Image analysis, English", lambda: photo("en"))
        await run("Image analysis, Bangla", lambda: photo("bn"))
    else:
        print("Image analysis: OFF, because no model for photos is set")
        failed = 1
    await run("Lab report, reading", reading)
    await run("Lab report, explained in English", lambda: explaining("en"))
    await run("Lab report, explained in Bangla", lambda: explaining("bn"))
    return failed


async def google_failures() -> int:
    """What Google really answers to a wrong key and a model that does not exist, and our own time limit."""
    question, failed = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}], 0
    for name, wanted, options in (
        ("Wrong key", APIStatusError, dict(key="not-a-real-key")), ("Model that does not exist", APIStatusError, dict(model="no-such-model-medinexa")),
        ("Too slow", APITimeoutError, dict(seconds=0.001)),
    ):
        try:
            await gemini_provider.complete(**(dict(messages=question, model=settings.ai_model, max_tokens=50, seconds=30) | options))
            print(f"{name}: FAILED, it was accepted")
            failed = 1
        except APIError as exc:
            good = isinstance(exc, wanted) and not (isinstance(exc, APIStatusError) and exc.response.status_code >= 500)
            print(f"{name}: {'OK, refused' if good else 'FAILED'}: {explain(exc)}")
            failed |= not good
    return failed


async def main(image: bool, everything: bool) -> int:
    print(f"Provider: {settings.ai_provider_name}\nModel: {settings.ai_model or '(not set)'}")
    if not settings.ai_key:
        print("FAILED: no API key. Put it in .env as " + {"groq": "GROQ_API_KEY.", "google_gemini": "GOOGLE_GEMINI_API_KEY."}.get(settings.AI_PROVIDER, "AI_API_KEY."))
        return 1
    if settings.AI_PROVIDER != "groq":
        google = settings.AI_PROVIDER == "google_gemini"
        print(f"Address: {settings.GOOGLE_GEMINI_BASE_URL}/interactions" if google else f"Address: {settings.AI_BASE_URL}, format {settings.AI_API_FORMAT}")
        try:
            names = await (gemini_provider if google else ai_provider).list_models()
            print("Models offered to your key: " + (", ".join(names) or "none"))
            if settings.ai_model and settings.ai_model not in names:
                print(f"WARNING: {settings.ai_model} is not in this list. No other model is used in its place: you decide.")
            elif settings.ai_model:
                print(f"{settings.ai_model}: available to your key")
        except (APIError, httpx.HTTPError) as exc:
            print(f"The model list failed: {explain(exc)}")
    if not settings.ai_model:
        print("FAILED: set AI_MODEL to one of the names in the list, then run this again.")
        return 1
    address = {"openai_compatible": settings.AI_BASE_URL, "google_gemini": settings.GOOGLE_GEMINI_BASE_URL}.get(settings.AI_PROVIDER, "")
    here = re.match(r"https?://(localhost|127\.)", address)
    if here:
        print("NOTE: this address is on this computer. It proves nothing about an outside provider.")
    tests = [("Text", "What is 2 + 3? Answer with the number.", settings.ai_model, r"\b5\b|five")]
    if image:
        url = "data:image/jpeg;base64," + base64.b64encode(picture_of_a_circle()).decode()
        tests.append(("Image", [{"type": "text", "text": "What shape and color is in this picture?"},
                                {"type": "image_url", "image_url": {"url": url}}], settings.ai_vision_model, "red"))
    failed = 0
    for name, content, model, expected in tests:
        if not model:
            print(f"{name}: FAILED, no model is set for it")
            failed = 1
            continue
        started = time.monotonic()
        try:
            answer = (await ask(content, model)).strip()
            good = bool(re.search(expected, answer, re.I))
            print(f"{name}: {'OK' if good else 'FAILED, this does not answer the question'} in {time.monotonic() - started:.1f} s: {answer[:200]}")
            failed |= not good
        except (APIError, httpx.HTTPError) as exc:
            print(f"{name}: FAILED: {explain(exc)}")
            failed = 1
    if everything and not failed:
        failed |= await features()
        if settings.AI_PROVIDER == "google_gemini":
            failed |= await google_failures()
    print("\nNOT WORKING YET" if failed else "\nThe program works. No outside provider was tested." if here else "\nREAL ANSWERS RECEIVED")
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", action="store_true")
    parser.add_argument("--all", action="store_true")
    chosen = parser.parse_args()
    sys.exit(asyncio.run(main(chosen.image or chosen.all, chosen.all)))
