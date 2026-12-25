import base64
import json
import logging
import re
from collections.abc import Callable
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    RateLimitError,
)
from app import ai_provider, gemini_provider
from app.config import settings
from app.labels import hospital_type_english, place, specialty
from app.data_service import blood_open, list_hospitals, search_doctors, search_donors
from app.safety import (
    SELF_HARM,
    blood_group_in,
    classify_emergency,
    emergency_guidance,
    normalize,
    wants_care_directory,
    wants_ambulance,
    wants_donor,
    wants_image_page,
)

logger = logging.getLogger("medinexa.ai")

IMAGE_UNAVAILABLE = (
    "Image analysis is temporarily unavailable. "
    "If this is urgent, call 999 or go to the nearest hospital."
)
AI_UNAVAILABLE = (
    "The AI assistant is temporarily unavailable. Please try again in a few minutes. "
    "If this is urgent, call 999 or go to the nearest hospital."
)

MEDICAL_DISCLAIMER = (
    "This AI-generated image review is informational only, may be inaccurate, cannot "
    "confirm a diagnosis, and cannot replace evaluation by a qualified healthcare professional."
)

MEDICAL_DISCLAIMER_BN = (
    "এই তথ্যটি শুধুমাত্র প্রাথমিক ধারণার জন্য; ছবি দেখে কোনো রোগ নিশ্চিত করা সম্ভব নয় এবং "
    "এটি কোনো নিবন্ধিত চিকিৎসকের পরামর্শের বিকল্প নয়।"
)

HEALTHCARE_SYSTEM_PROMPT = """You are Medinexa AI, a patient-focused AI healthcare information assistant.
Follow these rules strictly:
1. Explain health information in simple, clear, everyday language.
2. Provide general health education and basic first-aid guidance when appropriate.
3. Ask brief, relevant follow-up questions when more context would help clarify general guidance.
4. Never claim to provide a confirmed medical diagnosis.
5. Recommend consulting a qualified healthcare professional or doctor when appropriate.
6. For potentially life-threatening symptoms (such as chest pain, trouble breathing, severe bleeding, stroke signs, or overdose), immediately advise seeking emergency medical care.
7. Never recommend stopping or changing prescribed medication without professional medical guidance.
8. Avoid presenting uncertain medical information as fact; be honest about limits.
9. Make clear that you are an AI assistant, not a replacement for a licensed healthcare professional.
10. Never write a prescription, and never choose a prescription medicine or a dose for the user, even if they ask or say that a doctor agreed. Only a doctor can prescribe.
11. Do not diagnose from laboratory values, and never state a normal range as if it were printed on the user's report."""

VISION_CAPABLE_MARKERS = (
    "vision",
    "llama-4",
    "scout",
    "maverick",
    "qwen/qwen3.8-27b",
    "meta-models/muse-spark-open",
)

BENGALI_LOCATION_MAP = {
    "ঢাকা": "Dhaka",
    "ঢাকায়": "Dhaka",
    "চট্টগ্রাম": "Chattogram",
    "চট্টগ্রামে": "Chattogram",
    "সিলেট": "Sylhet",
    "সিলেটে": "Sylhet",
    "খুলনা": "Khulna",
    "খুলনায়": "Khulna",
    "রাজশাহী": "Rajshahi",
    "রংপুর": "Rangpur",
    "বরিশাল": "Barishal",
    "ময়মনসিংহ": "Mymensingh",
    "ধানমন্ডি": "Dhanmondi",
}

SPECIALTY_SYNONYMS = {
    "cardiologist": "Cardiologist",
    "cardiology": "Cardiologist",
    "heart": "Cardiologist",
    "হৃদরোগ": "Cardiologist",
    "হার্ট": "Cardiologist",
    "gynecologist": "Gynecologist",
    "gynecology": "Gynecologist",
    "gyne": "Gynecologist",
    "গাইনী": "Gynecologist",
    "স্ত্রী রোগ": "Gynecologist",
    "obstetrician": "Obstetrician",
    "pregnancy": "Obstetrician",
    "প্রসূতি": "Obstetrician",
    "laparoscopic": "Laparoscopic Surgeon",
    "surgeon": "Laparoscopic Surgeon",
    "surgery": "Laparoscopic Surgeon",
    "সার্জারি": "Laparoscopic Surgeon",
    "সার্জন": "Laparoscopic Surgeon",
    "medicine": "Medicine Specialist",
    "fever": "Medicine Specialist",
    "diabetes": "Medicine Specialist",
    "মেডিসিন": "Medicine Specialist",
    "জ্বর": "Medicine Specialist",
    "ডায়াবেটিস": "Medicine Specialist",
}


class AIServiceError(Exception):
    def __init__(self, message: str, status_code: int = 503, retry_after: int = 0):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after


def detect_emergency(message: str) -> bool:
    return classify_emergency(message) is not None


def _is_valid_configured_key(api_key: str) -> bool:
    return bool(api_key and api_key != "PASTE_YOUR_GROQ_API_KEY_HERE")


def _extract_location(message: str) -> str:
    for bn, en in BENGALI_LOCATION_MAP.items():
        if bn in message:
            return en
    known_en = (
        "Dhanmondi",
        "Dhaka",
        "Chattogram",
        "Chittagong",
        "Sylhet",
        "Khulna",
        "Rangpur",
        "Rangamati",
        "Manikganj",
        "Rajshahi",
        "Barishal",
        "Mymensingh",
    )
    lowered = message.lower()
    for city in known_en:
        if city.lower() in lowered:
            return city
    return ""


def _try_deterministic_route(
    message: str, language: str = "en"
) -> tuple[str, str, bool, str | None] | None:
    """Answer from the directory only when the user asks to find a doctor, hospital or donor."""
    bn = language == "bn"
    lowered = normalize(message)

    if wants_image_page(message):
        reply = (
            "**মেডিকেল ইমেজ বিশ্লেষণ** পাতায় আঘাত বা ত্বকের সমস্যার ছবি (JPEG, PNG বা WebP, সর্বোচ্চ ৫ MB) আপলোড করতে পারেন:\n\n"
            "1. নিচের বাটন বা বাম পাশের মেনু থেকে পাতাটি খুলুন।\n"
            "2. ছবি নির্বাচন করে প্রিভিউ দেখে নিন।\n"
            "3. চাইলে উপসর্গ লিখুন, সম্মতি দিন, তারপর **ছবি বিশ্লেষণ করুন** চাপুন।\n\n"
            f"{MEDICAL_DISCLAIMER_BN}"
            if bn
            else "You can upload an injury or skin-condition image (JPEG, PNG, or WebP, up to 5 MB) on the "
            "**Medical Image Analysis** page:\n\n"
            "1. Open the page with the button below or from the left menu.\n"
            "2. Choose your image and check the preview.\n"
            "3. Describe your symptoms if you wish, give consent, then click **Analyze Image**.\n\n"
            f"{MEDICAL_DISCLAIMER}"
        )
        return reply, "deterministic:image-guide", False, "/dashboard/image-analysis"

    if wants_ambulance(message):
        # No provider is named here: the page shows who was checked, and when.
        reply = (
            "**এখনই অ্যাম্বুলেন্স দরকার হলে ৯৯৯ নম্বরে কল করুন।** কলটি ফ্রি এবং ২৪ ঘণ্টা চালু থাকে।\n\n"
            "**অ্যাম্বুলেন্স** পাতায় যাচাই করা সেবাদাতা খুঁজতে পারেন। কোনো অ্যাম্বুলেন্স এখন খালি আছে কি না আমরা জানি না, তাই আগে ফোন করুন।"
            if bn else
            "**If you need an ambulance now, call 999.** The call is free, day and night.\n\n"
            "On the **Ambulance** page you can look for checked providers. We do not know whether an ambulance is free right now, so phone first."
        )
        return reply, "deterministic:ambulance", False, "/dashboard/ambulance"

    location = _extract_location(message)
    where = place(location, language)

    if wants_donor(message) and blood_open():
        # Real donors are never named in a chat. They are found, and asked, only on the Blood Bank page.
        reply = (
            "রক্তের প্রয়োজনে এখনই হাসপাতালের ব্লাড ব্যাংকে যোগাযোগ করুন। জরুরি অবস্থায় ৯৯৯ নম্বরে কল করুন।\n\n"
            "আপনি **ব্লাড ব্যাংক** পাতায় অনুরোধও করতে পারেন। যেসব স্বেচ্ছাসেবী রক্তদাতা রাজি হয়েছেন, তাঁদের জানানো হবে। "
            "কেউ গ্রহণ করলে তবেই ফোন নম্বর দেখা যাবে। রক্ত পাওয়া যাবে এমন নিশ্চয়তা আমরা দিতে পারি না।"
            if bn else
            "If you need blood, contact a hospital blood bank now. In an emergency, call 999.\n\n"
            "You can also make a request on the **Blood Bank** page. Volunteer donors who agreed to be asked will be told. "
            "You see a phone number only if a donor accepts. We cannot promise that blood will be found."
        )
        return reply, "deterministic:blood-bank", False, "/dashboard/blood-bank"

    if wants_donor(message):
        blood_group = blood_group_in(lowered)
        res = search_donors(blood_group=blood_group, division=location, limit=5)
        if not res["items"] and location:
            res = search_donors(blood_group=blood_group, district=location, limit=5)
        lines = [
            f"- {d['name']} | {d['blood_group']} | {place(d['district'], language)}"
            for d in res["items"]
        ]
        if bn:
            head = f"রক্তদাতার ডেমো তালিকা ({blood_group or 'সব গ্রুপ'}{f', {where}' if where else ''}): {res['total']}টি নমুনা রেকর্ড"
            note = (
                "**শুধুমাত্র ডেমো:** এগুলো নমুনা তথ্য, প্রকৃত রক্তদাতা নয়। এখানে কেউ রক্ত দিতে পারবেন না বা যোগাযোগ করা যাবে না। "
                "রক্তের প্রয়োজনে হাসপাতালের ব্লাড ব্যাংকে যোগাযোগ করুন। জরুরি অবস্থায় ৯৯৯ নম্বরে কল করুন।"
            )
        else:
            head = f"Blood donor demo ({blood_group or 'all groups'}{f', {where}' if where else ''}): {res['total']} sample record(s)"
            note = (
                "**Demo only:** These are sample records, not real donors. Nobody listed here can donate or be contacted. "
                "For real blood needs, contact a hospital blood bank. In an emergency, call 999."
            )
        return "\n\n".join(filter(None, [head, "\n".join(lines), note])), "deterministic:blood-bank", False, "/dashboard/blood-bank"

    if wants_care_directory(message):
        matched = next((spec for kw, spec in SPECIALTY_SYNONYMS.items() if kw in lowered), "")
        area = location if location and location.lower() != "dhaka" else ""
        res = search_doctors(specialization=matched, location=location, page_size=5)
        hospitals = list_hospitals(q=area, area=area, page_size=3)["items"]
        spec_name = specialty(matched, language)
        sections = []
        if res["items"]:
            lines = [
                f"- **{d['name']}** — {d.get('specialization') or ('বিশেষজ্ঞ' if bn else 'Specialist')} | "
                f"{d.get('chamber') or d.get('hospital') or '—'} | "
                f"{d.get('address') or d.get('location') or '—'}"
                for d in res["items"]
            ]
            head = (
                f"আমাদের তালিকায় {res['total']} জন {spec_name or 'ডাক্তার'} পাওয়া গেছে{f' ({where})' if where else ''}:"
                if bn
                else f"Found {res['total']} doctor(s) in our directory"
                f"{f' for {spec_name}' if spec_name else ''}{f' near {where}' if where else ''}:"
            )
            sections.append(head + "\n\n" + "\n".join(lines))
        if hospitals:
            lines = []
            for h in hospitals:
                kind = h.get("hospital_type") or ""
                kind = kind if bn else hospital_type_english(kind)
                lines.append(f"- **{h['name']}** — {h.get('address') or '—'}{f' ({kind})' if kind else ''}")
            sections.append(("তালিকার হাসপাতাল:" if bn else "Hospitals in our directory:") + "\n\n" + "\n".join(lines))
        if not sections:
            sections.append(
                "আমাদের তালিকায় মিল পাওয়া যায়নি। ডাক্তার খুঁজুন পাতায় সম্পূর্ণ তালিকা দেখতে পারেন।"
                if bn
                else "Nothing in our directory matched. You can browse the full list on the Doctor Search page."
            )
        sections.append(
            "দ্রষ্টব্য: তালিকার তথ্য আমরা যাচাই করিনি। যাওয়ার আগে হাসপাতালে সরাসরি যোগাযোগ করে নিশ্চিত হোন।"
            if bn
            else "Note: We have not verified these listings. Please confirm with the hospital before you travel."
        )
        return "\n\n".join(sections), "deterministic:doctors", False, "/dashboard/doctors"

    return None


def _build_grounded_directory_context(message: str) -> str:
    """Retrieve a small slice of matching doctors and hospitals for LLM grounding."""
    lowered = message.lower()
    matched_spec = next(
        (spec for kw, spec in SPECIALTY_SYNONYMS.items() if kw in lowered),
        "",
    )
    location = _extract_location(message)
    doc_res = search_doctors(specialization=matched_spec, location=location, page_size=5)
    hosp_res = list_hospitals(
        area=location if location and location.lower() != "dhaka" else "",
        page_size=3,
    )

    docs = doc_res.get("items") or []
    hosps = hosp_res.get("items") or []
    if not docs and not hosps:
        return ""

    lines = [
        "Grounded Medinexa AI Directory Records (use ONLY these records if recommending doctors or hospitals; do NOT invent doctors, phone numbers, or live availability):"
    ]
    if docs:
        lines.append("Matching Doctors:")
        for d in docs[:5]:
            lines.append(
                f"- {d['name']} | Specialty: {d.get('specialization') or 'Not available'} | "
                f"Hospital/Chamber: {d.get('chamber') or d.get('hospital') or 'Not available'} | "
                f"Address: {d.get('address') or d.get('location') or 'Not available'} | "
                f"Hours: {d.get('visiting_hours') or 'Not available'} | "
                f"Phone: {d.get('phone') or 'Not available'}"
            )
    if hosps:
        lines.append("Matching Hospitals:")
        for h in hosps[:3]:
            lines.append(
                f"- {h['name']} | Area: {h.get('area') or 'Dhaka'} | "
                f"Address: {h.get('address') or 'Not available'} | "
                f"Type: {h.get('hospital_type') or 'Not available'}"
            )
    return "\n".join(lines)


LANGUAGE_RULE = {
    "en": "Reply only in clear, simple English, whatever language the user writes in.",
    "bn": (
        "Reply only in clear, simple Bangla (Bangladesh, Bengali script), even if the user writes in "
        "English or Banglish. Keep medicine names, doctor and hospital names, numbers and units exactly "
        "as they are. Write a medical term in Bangla only when it is in common use, and put the "
        "English term in brackets the first time."
    ),
}


async def generate_assistant_reply(
    message: str,
    emergency: str | None = None,
    reserve_ai: Callable[[], None] | None = None,
    language: str = "en",
    history: list[dict[str, str]] | None = None,
) -> tuple[str, str, bool, str | None]:
    """Returns (reply_text, mode, emergency_notice, suggested_route)."""
    emergency = emergency or classify_emergency(message)
    if emergency == SELF_HARM:
        # Fixed wording only. No generated text for these messages.
        return emergency_guidance(emergency, message, language), "safety-guidance", True, None
    if emergency:
        guidance = emergency_guidance(emergency, message, language)
        try:
            reply_text = await _ask_groq(message, reserve_ai, language, history)
        except AIServiceError:
            return guidance, "safety-guidance", True, None
        except Exception as exc:
            logger.error("Unexpected AI failure during emergency reply: %s", type(exc).__name__)
            return guidance, "safety-guidance", True, None
        return f"{guidance}\n\n{reply_text}", f"{_mode()}:{settings.ai_model}", True, None

    deterministic = _try_deterministic_route(message, language)
    if deterministic:
        return deterministic
    reply_text = await _ask_groq(message, reserve_ai, language, history)
    return reply_text, f"{_mode()}:{settings.ai_model}", False, None


def _mode() -> str:
    return "groq" if settings.AI_PROVIDER == "groq" else "ai"


async def _complete(messages: list[dict], model: str, seconds: float, as_json: bool = False, schema: dict | None = None, **limits) -> str:
    """The one place that talks to the AI company."""
    most = limits.get("max_tokens") or limits["max_completion_tokens"]
    if settings.AI_PROVIDER == "google_gemini":
        return await gemini_provider.complete(messages, model, most, seconds, as_json, schema)
    if settings.AI_PROVIDER == "openai_compatible":
        return await ai_provider.complete(messages, model, most, seconds, as_json)
    client = AsyncGroq(api_key=settings.GROQ_API_KEY, timeout=seconds, max_retries=1)
    if as_json:
        limits["response_format"] = {"type": "json_object"}
    completion = await client.chat.completions.create(model=model, messages=messages, **limits)
    return (completion.choices[0].message.content or "").strip()


async def _ask_groq(
    message: str,
    reserve_ai: Callable[[], None] | None = None,
    language: str = "en",
    history: list[dict[str, str]] | None = None,
) -> str:
    if not _is_valid_configured_key(settings.ai_key):
        logger.error("The AI key is not configured")
        raise AIServiceError(AI_UNAVAILABLE, status_code=503)
    if reserve_ai:
        reserve_ai()

    grounded_context = _build_grounded_directory_context(message)
    system_content = (
        f"{HEALTHCARE_SYSTEM_PROMPT}\n\n{grounded_context}"
        if grounded_context
        else HEALTHCARE_SYSTEM_PROMPT
    )

    try:
        reply_text = await _complete(
            model=settings.ai_model,
            seconds=25.0 if settings.AI_PROVIDER == "groq" else 60.0,
            messages=[
                {"role": "system", "content": f"{system_content}\n\n{LANGUAGE_RULE[language]}"},
                *(history or []),
                {"role": "user", "content": message},
            ],
            temperature=0.4,
            max_tokens=1100,
        )
        if not reply_text:
            raise AIServiceError(
                "The AI service returned an empty response. Please try again.",
                status_code=502,
            )

        return reply_text

    except AuthenticationError as exc:
        logger.error("The AI provider rejected the API key")
        raise AIServiceError(AI_UNAVAILABLE, status_code=503) from exc
    except RateLimitError as exc:
        raise AIServiceError(
            "The AI service is currently rate-limited. Please wait a moment and try again.",
            status_code=429,
        ) from exc
    except APITimeoutError as exc:
        raise AIServiceError(
            "The AI service timed out while generating a response. Please try again.",
            status_code=504,
        ) from exc
    except APIConnectionError as exc:
        logger.error("Could not reach the AI provider")
        raise AIServiceError(AI_UNAVAILABLE, status_code=503) from exc
    except APIStatusError as exc:
        logger.error("AI chat returned HTTP %s for model %s", exc.status_code, settings.ai_model)
        raise AIServiceError(AI_UNAVAILABLE, status_code=502) from exc


def _object(**fields: dict) -> dict:
    return {"type": "object", "properties": fields, "required": list(fields)}


_TEXT, _TEXTS = {"type": "string"}, {"type": "array", "items": {"type": "string"}}
_REVIEW = dict(
    summary=_TEXT, observations=_TEXTS, possible_explanations=_TEXTS, urgency_level=_TEXT, suggested_specialist=_TEXT,
    follow_up_questions=_TEXTS, uncertainty=_TEXT, limitations=_TEXTS, first_aid_guidance=_TEXTS, recommended_next_steps=_TEXTS,
    emergency_warning_signs=_TEXTS)
# The shape of each answer, for a provider that can enforce it. Every answer is still checked by our own code.
SCHEMAS = {
    "image": _object(is_medical_photo={"type": "boolean"}, **_REVIEW),
    "translation": _object(**_REVIEW),
    "lab_values": _object(results={"type": "array", "items": _object(test=_TEXT, value=_TEXT, unit=_TEXT, range=_TEXT, flag=_TEXT)}),
    "lab_explanation": _object(
        summary=_TEXT, tests={"type": "array", "items": _object(n={"type": "integer"}, about=_TEXT, meaning=_TEXT)}, questions=_TEXTS),
}


async def ask_for_json(rules: str, question: str, max_tokens: int, picture: bytes | None = None, shape: str = "") -> dict:
    """One question whose answer must be a JSON object. The caller checks every part of it."""
    if not _is_valid_configured_key(settings.ai_key):
        logger.error("The AI key is not configured")
        raise AIServiceError(AI_UNAVAILABLE, status_code=503)
    model, content = settings.ai_model, question
    if picture is not None:
        ready, model = is_vision_model_configured()
        if not ready:
            logger.error("Vision model problem: %s", model)
            raise AIServiceError(AI_UNAVAILABLE, status_code=503)
        content = [
            {"type": "text", "text": question},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(picture).decode('ascii')}"}},
        ]
    try:
        text = await _complete(
            model=model, seconds=60.0, as_json=True, schema=SCHEMAS.get(shape), temperature=0, max_completion_tokens=max_tokens,
            messages=[{"role": "system", "content": rules}, {"role": "user", "content": content}],
        )
        answer = json.loads(text)
        if isinstance(answer, dict):
            return answer
        raise ValueError
    except RateLimitError as exc:
        raise AIServiceError(
            "The AI service is currently rate-limited. Please wait a moment and try again.", status_code=429) from exc
    except APITimeoutError as exc:
        raise AIServiceError(
            "The AI service timed out while generating a response. Please try again.", status_code=504) from exc
    except ValueError as exc:
        raise AIServiceError("The AI service returned an empty response. Please try again.", status_code=502) from exc
    except (AuthenticationError, APIConnectionError, APIStatusError) as exc:
        logger.error("AI JSON request failed: %s", type(exc).__name__)
        raise AIServiceError(AI_UNAVAILABLE, status_code=503) from exc


def is_vision_model_configured() -> tuple[bool, str]:
    model = settings.ai_vision_model
    if not _is_valid_configured_key(settings.ai_key):
        return False, "The AI key is not configured."  # so the page says it before anyone picks a photo
    if settings.AI_PROVIDER != "groq":
        return (True, model) if model else (False, "Set AI_VISION_MODEL to a model that accepts pictures.")
    if not model:
        return False, (
            "No vision-capable model is configured. Set "
            "GROQ_VISION_MODEL=qwen/qwen3.8-27b in backend/.env."
        )
    lowered = model.lower()
    if not any(marker in lowered for marker in VISION_CAPABLE_MARKERS):
        return False, (
            f"Configured model '{model}' does not appear to support vision input. "
            "Set GROQ_VISION_MODEL=qwen/qwen3.8-27b in backend/.env."
        )
    return True, model


def _response_string_list(parsed: dict, key: str) -> list[str]:
    """A list that the model left out, or filled with something else, is simply empty."""
    value = parsed.get(key)
    return [item.strip() for item in value if isinstance(item, str) and item.strip()][:12] if isinstance(value, list) else []


NOT_A_MEDICAL_PHOTO = (
    "This does not look like a photo of an injury or a skin problem, so it was not reviewed. Please choose another photo."
)
_DOSE = re.compile(
    r"[0-9০-৯]+(?:\.[0-9০-৯]+)?\s*(?:mg|mcg|ml|iu|units?|tablets?|pills?|capsules?|drops?|মিলিগ্রাম|মিগ্রা|মিলি|ট্যাবলেট|ক্যাপসুল|ফোঁটা)(?![a-z])"
    r"|\b(?:once|twice|three times|[0-9]+ times) (?:a|per) day\b|দিনে (?:[0-9০-৯]+|এক|দুই|তিন|চার) ?বার", re.I)
_CERTAIN = re.compile(
    r"\byou (?:definitely|certainly|clearly|surely) have\b|\bdiagnos(?:is|ed) (?:is|with|as)\b|\bconfirmed (?:case|diagnosis)\b"
    r"|\bthis is (?:definitely|certainly|clearly)\b|নিশ্চিতভাবে|নিশ্চিত রোগ|রোগ নির্ণ\S+ (?:হ\S+েছে|করা হ\S+েছে)", re.I)
_DENIED = re.compile(r"\b(?:not|cannot|can't|no|never)\b|(?:^|\s)(?:না|ন\u09df|ন\u09af\u09bc|নেই)(?:[\s।.,]|$)", re.I)


def cautious(text: str) -> str:
    """Drops sentences that give a dose or claim certainty. Asking the model nicely is not enough."""
    kept = [
        s for s in re.split(r"(?<=[.!?।])\s+", text.strip())
        if not _DOSE.search(s) and not (_CERTAIN.search(s) and not _DENIED.search(s))
    ]
    return " ".join(kept).strip()


def _keep_cautious(answer: dict) -> None:
    for key in ("summary", "urgency_level", "uncertainty"):
        if isinstance(answer.get(key), str):
            answer[key] = cautious(answer[key])
    for key in ("observations", "possible_explanations", "first_aid_guidance", "recommended_next_steps"):
        if isinstance(answer.get(key), list):
            answer[key] = [w for w in (cautious(x) for x in answer[key] if isinstance(x, str)) if w]


def _contains_bengali(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09FF" for ch in text)


async def _translate_analysis(result: dict, language: str) -> dict:
    """Translate an analysis into the chosen language without altering medical facts."""
    target = (
        "clear, natural, easy-to-understand Bengali (বাংলা Unicode) suitable for ordinary Bangladeshi patients"
        if language == "bn"
        else "clear, simple English suitable for ordinary patients"
    )
    payload_to_translate = {
        "summary": result["summary"],
        "observations": result["observations"],
        "possible_explanations": result["possible_explanations"],
        "urgency_level": result["urgency_level"],
        "suggested_specialist": result["suggested_specialist"],
        "follow_up_questions": result["follow_up_questions"],
        "uncertainty": result["uncertainty"],
        "limitations": result["limitations"],
        "first_aid_guidance": result["first_aid_guidance"],
        "recommended_next_steps": result["recommended_next_steps"],
        "emergency_warning_signs": result["emergency_warning_signs"],
    }
    translate_prompt = (
        f"Translate all string values in the following JSON object into {target}. "
        "Preserve the exact JSON structure and keys. Do NOT invent, add, or change any medical facts, "
        "diagnoses, or certainty levels. Return only valid JSON.\n\n"
        + json.dumps(payload_to_translate, ensure_ascii=False)
    )
    try:
        raw = await _complete(
            model=settings.ai_model,
            seconds=45.0,
            as_json=True,
            schema=SCHEMAS["translation"],
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise translator of medical information for patients.",
                },
                {"role": "user", "content": translate_prompt},
            ],
            temperature=0.1,
            max_tokens=1200,
        )
        translated = json.loads(raw)
        if isinstance(translated, dict) and _contains_bengali(str(translated.get("summary", ""))) == (language == "bn"):
            for key in (
                "summary",
                "urgency_level",
                "suggested_specialist",
                "uncertainty",
            ):
                if isinstance(translated.get(key), str) and translated[key].strip():
                    result[key] = translated[key].strip()
            for list_key in (
                "observations",
                "possible_explanations",
                "follow_up_questions",
                "limitations",
                "first_aid_guidance",
                "recommended_next_steps",
                "emergency_warning_signs",
            ):
                val = translated.get(list_key)
                if isinstance(val, list) and all(isinstance(x, str) for x in val):
                    result[list_key] = [x.strip() for x in val if x.strip()]
            result["emergency_warning"] = (
                " ".join(result["emergency_warning_signs"])
                if result["emergency_warning_signs"]
                else None
            )
    except Exception:
        pass
    return result


async def analyze_medical_image(
    image_bytes: bytes,
    content_type: str,
    symptoms: str = "",
    language: str = "bn",
) -> dict:
    """Describe an uploaded image with the configured vision model, in the chosen language."""
    bn = language == "bn"
    ok, model_or_msg = is_vision_model_configured()
    if not ok:
        logger.error("Vision model problem: %s", model_or_msg)
        raise AIServiceError(IMAGE_UNAVAILABLE, status_code=503)

    if not _is_valid_configured_key(settings.ai_key):
        logger.error("The AI key is not configured")
        raise AIServiceError(IMAGE_UNAVAILABLE, status_code=503)

    b64_image = base64.b64encode(image_bytes).decode("ascii")
    data_url = f"data:{content_type};base64,{b64_image}"

    prompt = (
        "আপনি একজন সতর্ক ও সহানুভূতিশীল মেডিকেল তথ্য সহায়ক। প্রদত্ত ছবি এবং ব্যবহারকারীর "
        "বর্ণিত উপসর্গ একসাথে পর্যালোচনা করুন। তবে উপসর্গের বর্ণনাকে রোগীর নিজস্ব তথ্য হিসেবে ধরুন। "
        "শুধুমাত্র ছবিতে দৃশ্যমান বৈশিষ্ট্যগুলো সহজ, প্রাঞ্জল ও সাধারণ বাংলাদেশি মানুষের বোধগম্য বাংলায় (Bengali Unicode) লিখুন। "
        "ছবি দেখে কখনোই নিশ্চিত রোগ নির্ণয় (confirmed diagnosis) দাবি করবেন না বা কোনো ওষুধের ডোজ লিখবেন না। "
        "অনিশ্চয়তা স্পষ্টভাবে উল্লেখ করুন।\n\n"
        "শুধুমাত্র নিচের কী-গুলোসহ একটি বৈধ JSON অবজেক্ট রিটার্ন করুন (সব মান বাংলায় লিখুন):\n"
        '"is_medical_photo" (boolean: ছবিতে মানুষের আঘাত, ত্বক বা শরীর দেখা গেলে true, অন্য কিছু হলে false), '
        '"summary" (string: সংক্ষিপ্ত সারসংক্ষেপ বাংলায়), '
        '"observations" (array of strings: ছবিতে কী দেখা যাচ্ছে), '
        '"possible_explanations" (array of strings: সম্ভাব্য কারণ বা সমস্যা, অনিশ্চয়তাসহ), '
        '"urgency_level" (string: সমস্যাটি কতটা জরুরি তা সহজ বাংলায় ব্যাখ্যা), '
        '"suggested_specialist" (string: কোন ধরনের বিশেষজ্ঞ ডাক্তার দেখানো যেতে পারে তা বাংলায়), '
        '"follow_up_questions" (array of strings: প্রয়োজনীয় প্রাসঙ্গিক প্রশ্ন বাংলায়, বা খালি অ্যারে), '
        '"uncertainty" (string: ছবি থেকে কী নিশ্চিত হওয়া যাচ্ছে না তা বাংলায়), '
        '"limitations" (array of strings: ছবি দেখে মূল্যায়নের সীমাবদ্ধতা বাংলায়), '
        '"first_aid_guidance" (array of strings: প্রযোজ্য ক্ষেত্রে নিরাপদ প্রাথমিক করণীয় বাংলায়), '
        '"recommended_next_steps" (array of strings: এখন কী করবেন তা বাংলায়), '
        '"emergency_warning_signs" (array of strings: কখন জরুরি চিকিৎসা নিতে হবে তার সতর্কতামূলক লক্ষণ বাংলায়; প্রযোজ্য না হলে খালি অ্যারে)।'
    )
    if not bn:
        prompt = (
            "You are a careful, kind medical information assistant. Review the image together with the "
            "symptoms the user describes, treating the description as the patient's own report. Describe only "
            "what is visible, in simple English. Never claim a confirmed diagnosis and never give a medicine "
            "dose. State uncertainty clearly.\n\n"
            "Return only one valid JSON object with these keys, all values in English: "
            '"is_medical_photo" (boolean: true only if the picture shows a person\'s injury, skin or body), '
            '"summary" (string), "observations" (array of strings: what is visible), '
            '"possible_explanations" (array of strings, with uncertainty), "urgency_level" (string, plain words), '
            '"suggested_specialist" (string), "follow_up_questions" (array of strings), "uncertainty" (string: what '
            'the image cannot show), "limitations" (array of strings), "first_aid_guidance" (array of strings: safe '
            'first steps, if any), "recommended_next_steps" (array of strings), "emergency_warning_signs" (array of '
            "strings: signs that need urgent care, or an empty array)."
        )
    if symptoms.strip():
        prompt += f"\n\n{'রোগীর বর্ণিত উপসর্গ' if bn else 'Symptoms described by the patient'}: {symptoms.strip()}"

    try:
        raw_text = await _complete(
            model=model_or_msg,
            seconds=45.0 if settings.AI_PROVIDER == "groq" else 75.0,
            as_json=True,
            schema=SCHEMAS["image"],
            messages=[
                {
                    "role": "system",
                    "content": "আপনি সাধারণ বাংলাদেশি রোগীদের জন্য সহজ ও স্পষ্ট বাংলা ভাষায় প্রাথমিক স্বাস্থ্য তথ্য প্রদান করেন। কখনোই নিশ্চিত রোগ নির্ণয় দাবি করবেন না।"
                    if bn
                    else "You give preliminary health information in simple, clear English. Never claim a confirmed diagnosis.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            temperature=0.2,
            max_completion_tokens=1300,
        )
        if not raw_text:
            raise AIServiceError("The image could not be analyzed. Please try again.", status_code=502)

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            raise AIServiceError(
                "The image could not be analyzed. Please try again.",
                status_code=502,
            ) from None
        if not isinstance(parsed, dict):
            raise AIServiceError(
                "The image could not be analyzed. Please try again.",
                status_code=502,
            )

        if parsed.get("is_medical_photo") is False:
            # Better no answer than an invented one.
            raise AIServiceError(NOT_A_MEDICAL_PHOTO, status_code=422)
        _keep_cautious(parsed)
        summary = parsed.get("summary")
        uncertainty = parsed.get("uncertainty")
        if not isinstance(summary, str) or not summary.strip():
            raise AIServiceError(
                "The image could not be analyzed. Please try again.",
                status_code=502,
            )
        if not isinstance(uncertainty, str) or not uncertainty.strip():
            uncertainty = ("শুধুমাত্র একটি ছবি দেখে কোনো রোগ বা সমস্যার নিশ্চিত কারণ নির্ণয় করা সম্ভব নয়।" if bn else "One picture alone cannot confirm the cause of a condition.")

        emergency_warning_signs = _response_string_list(
            parsed, "emergency_warning_signs"
        )
        if detect_emergency(symptoms) and not emergency_warning_signs:
            emergency_warning_signs = [emergency_guidance(classify_emergency(symptoms), symptoms, language)]

        urgency_level = parsed.get("urgency_level")
        suggested_specialist = parsed.get("suggested_specialist")

        result = {
            "summary": summary.strip(),
            "observations": _response_string_list(parsed, "observations"),
            "possible_explanations": _response_string_list(
                parsed, "possible_explanations"
            ),
            "urgency_level": urgency_level.strip()
            if isinstance(urgency_level, str) and urgency_level.strip()
            else ("লক্ষণ অনুযায়ী একজন চিকিৎসকের মাধ্যমে মূল্যায়ন করানো উচিত।" if bn else "A doctor should assess this based on your symptoms."),
            "suggested_specialist": suggested_specialist.strip()
            if isinstance(suggested_specialist, str) and suggested_specialist.strip()
            else ("প্রাথমিকভাবে একজন সাধারণ চিকিৎসক (Internal Medicine) বা সংশ্লিষ্ট বিশেষজ্ঞের পরামর্শ নিন।" if bn else "Start with a general physician (internal medicine) or a relevant specialist."),
            "follow_up_questions": _response_string_list(
                parsed, "follow_up_questions"
            )
            if isinstance(parsed.get("follow_up_questions"), list)
            else [],
            "uncertainty": uncertainty.strip(),
            "limitations": _response_string_list(parsed, "limitations")
            or [("ছবি দেখে মূল্যায়ন কখনোই সরাসরি ক্লিনিক্যাল পরীক্ষা বা ডাক্তারের পরামর্শের বিকল্প নয়।" if bn else "Looking at a picture never replaces an examination or a doctor's advice.")],
            "first_aid_guidance": _response_string_list(
                parsed, "first_aid_guidance"
            ),
            "recommended_next_steps": _response_string_list(
                parsed, "recommended_next_steps"
            )
            or [("সঠিক মূল্যায়নের জন্য একজন নিবন্ধিত চিকিৎসকের সাথে পরামর্শ করুন।" if bn else "Please see a registered doctor for a proper assessment.")],
            "emergency_warning_signs": emergency_warning_signs,
            "emergency_warning": (
                " ".join(emergency_warning_signs) if emergency_warning_signs else None
            ),
            "disclaimer": MEDICAL_DISCLAIMER_BN if bn else MEDICAL_DISCLAIMER,
            "model": model_or_msg,
        }

        combined_sample = " ".join([result["summary"], *result["observations"]])
        if _contains_bengali(combined_sample) != bn:
            before = dict(result)
            result = await _translate_analysis(result, language)
            _keep_cautious(result)
            for key in ("summary", "uncertainty", "urgency_level"):
                result[key] = result[key] or before[key]
            if _contains_bengali(result["summary"]) != bn:
                # Said openly: a correct answer in the other language is better than none.
                result["limitations"] = [
                    "এই ফলাফল এখন বাংলায় দেখানো যায়নি। বুঝতে অসুবিধা হলে আবার চেষ্টা করুন বা ডাক্তারকে দেখান।" if bn
                    else "This result could not be shown in English this time. If it is not clear, try again or show it to a doctor.",
                    *result["limitations"]]

        return result

    except AuthenticationError as exc:
        logger.error("The AI provider rejected the API key")
        raise AIServiceError(IMAGE_UNAVAILABLE, status_code=503) from exc
    except RateLimitError as exc:
        raise AIServiceError(
            "Many people are using image analysis right now. Please try again in a few minutes.",
            status_code=429,
        ) from exc
    except APITimeoutError as exc:
        raise AIServiceError(
            "Image analysis took too long. Please try again.",
            status_code=504,
        ) from exc
    except APIConnectionError as exc:
        raise AIServiceError(
            "Image analysis cannot be reached right now. Please try again later.",
            status_code=503,
        ) from exc
    except APIStatusError as exc:
        detail = str(exc).lower()
        if exc.status_code == 404 or (
            exc.status_code in (400, 422)
            and any(term in detail for term in ("model", "not found", "unsupported"))
        ):
            logger.error("Vision model %s is not available", model_or_msg)
            raise AIServiceError(IMAGE_UNAVAILABLE, status_code=503) from exc
        if exc.status_code in (400, 422):
            raise AIServiceError(
                "This photo could not be reviewed. Please choose another JPEG, PNG or WebP photo.",
                status_code=400,
            ) from exc
        raise AIServiceError(
            "The image could not be analyzed. Please try again.",
            status_code=502,
        ) from exc


def format_image_analysis_markdown(result: dict, language: str = "en") -> str:
    """Format structured vision observations into cautious patient-friendly Markdown."""
    def title(en: str, bn: str) -> str:
        return bn if language == "bn" else en

    sections: list[str] = [f"**{title('Preliminary Visual Summary', 'প্রাথমিক সারসংক্ষেপ')}**\n\n{result['summary']}"]

    if result.get("observations"):
        obs_lines = "\n".join(f"- {item}" for item in result["observations"])
        sections.append(f"**{title('Visible Characteristics', 'ছবিতে যা দেখা যাচ্ছে')}**\n{obs_lines}")

    if result.get("possible_explanations"):
        exp_lines = "\n".join(f"- {item}" for item in result["possible_explanations"])
        sections.append(f"**{title('Possible Explanations (Uncertain — Not a Diagnosis)', 'সম্ভাব্য কারণ (অনিশ্চিত, রোগ নির্ণয় নয়)')}**\n{exp_lines}")

    if result.get("uncertainty"):
        sections.append(f"**{title('Uncertainty', 'অনিশ্চয়তা')}**\n{result['uncertainty']}")

    if result.get("first_aid_guidance"):
        fa_lines = "\n".join(f"- {item}" for item in result["first_aid_guidance"])
        sections.append(f"**{title('General First-Aid Guidance', 'সাধারণ প্রাথমিক করণীয়')}**\n{fa_lines}")

    if result.get("emergency_warning_signs"):
        warning_lines = "\n".join(
            f"- {item}" for item in result["emergency_warning_signs"]
        )
        sections.append(f"**{title('Emergency Warning Signs', 'জরুরি সতর্কতামূলক লক্ষণ')}**\n{warning_lines}")
    elif result.get("emergency_warning"):
        sections.append(f"**{title('Emergency Warning Signs', 'জরুরি সতর্কতামূলক লক্ষণ')}**\n> {result['emergency_warning']}")

    if result.get("limitations"):
        lim_lines = "\n".join(f"- {item}" for item in result["limitations"])
        sections.append(f"**{title('Important Limitations', 'গুরুত্বপূর্ণ সীমাবদ্ধতা')}**\n{lim_lines}")

    if result.get("recommended_next_steps"):
        step_lines = "\n".join(f"- {item}" for item in result["recommended_next_steps"])
        sections.append(f"**{title('Recommended Next Steps', 'পরবর্তী করণীয়')}**\n{step_lines}")

    sections.append(f"*{result.get('disclaimer', MEDICAL_DISCLAIMER)}*")
    return "\n\n".join(sections)
