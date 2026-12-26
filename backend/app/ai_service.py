import base64
import json
import re
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    RateLimitError,
)
from app.config import settings
from app.data_service import list_hospitals, search_doctors, search_donors

EMERGENCY_KEYWORDS = (
    "chest pain",
    "can't breathe",
    "cannot breathe",
    "shortness of breath",
    "difficulty breathing",
    "severe bleeding",
    "heavy bleeding",
    "unconscious",
    "stroke",
    "heart attack",
    "seizure",
    "suicidal",
    "overdose",
    "anaphylaxis",
    "বুকে ব্যথা",
    "শ্বাসকষ্ট",
    "শ্বাস নিতে কষ্ট",
    "অজ্ঞান",
    "প্রচুর রক্তপাত",
    "খিঁচুনি",
)

EMERGENCY_GUIDANCE = (
    "URGENT SAFETY NOTICE: If you or someone nearby is experiencing chest pain, "
    "trouble breathing, severe bleeding, sudden weakness, or another potentially "
    "life-threatening symptom, please call your local emergency number immediately "
    "(e.g., 999 in Bangladesh or 911 in the US) or go to the nearest hospital emergency department."
)

MEDICAL_DISCLAIMER = (
    "This AI-generated image review is informational only, may be inaccurate, cannot "
    "confirm a diagnosis, and cannot replace evaluation by a qualified healthcare professional."
)

MEDICAL_DISCLAIMER_BN = (
    "এই তথ্যটি শুধুমাত্র প্রাথমিক ধারণার জন্য; ছবি দেখে কোনো রোগ নিশ্চিত করা সম্ভব নয় এবং "
    "এটি কোনো নিবন্ধিত চিকিৎসকের পরামর্শের বিকল্প নয়।"
)

EMERGENCY_GUIDANCE_BN = (
    "জরুরি সতর্কতা: আপনার বা আশেপাশের কারও বুকে ব্যথা, শ্বাসকষ্ট, প্রচুর রক্তপাত, অজ্ঞান হয়ে যাওয়া "
    "বা জীবন-সংকটাপন্ন কোনো উপসর্গ থাকলে দেরি না করে অবিলম্বে নিকটস্থ হাসপাতালের জরুরি বিভাগে যান "
    "অথবা ৯৯৯ নম্বরে কল করুন।"
)

HEALTHCARE_SYSTEM_PROMPT = """You are Doctor SphareAi, a patient-focused AI healthcare information assistant.
Follow these rules strictly:
1. Explain health information in simple, clear, everyday language.
2. Provide general health education and basic first-aid guidance when appropriate.
3. Ask brief, relevant follow-up questions when more context would help clarify general guidance.
4. Never claim to provide a confirmed medical diagnosis.
5. Recommend consulting a qualified healthcare professional or doctor when appropriate.
6. For potentially life-threatening symptoms (such as chest pain, trouble breathing, severe bleeding, stroke signs, or overdose), immediately advise seeking emergency medical care.
7. Never recommend stopping or changing prescribed medication without professional medical guidance.
8. Avoid presenting uncertain medical information as fact; be honest about limits.
9. Make clear that you are an AI assistant, not a replacement for a licensed healthcare professional."""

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
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def detect_emergency(message: str) -> bool:
    lowered = message.lower()
    return any(keyword in lowered for keyword in EMERGENCY_KEYWORDS)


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


def _try_deterministic_route(message: str) -> tuple[str, str, bool, str | None] | None:
    """Handle doctor search, blood donor search, and image analysis navigation deterministically."""
    lowered = message.lower()

    # 1. Image Analysis guidance & link
    if any(
        phrase in lowered
        for phrase in ("image analysis", "image processing", "upload image", "analyze image", "xray", "x-ray")
    ):
        reply = (
            "You can upload an injury or skin-condition image (JPEG, PNG, or WebP, up to 5 MB) on the **Medical Image Analysis** page:\n\n"
            "1. Open `/dashboard/industrial-defect` using the button below or the left sidebar.\n"
            "2. Drag & drop or click to select your image and review the preview.\n"
            "3. Optionally describe your symptoms, then click **Analyze Image**.\n\n"
            f"{MEDICAL_DISCLAIMER}"
        )
        return reply, "deterministic:image-guide", False, "/dashboard/industrial-defect"

    # 2. Blood Donor deterministic search (supports English & Bengali)
    bg_match = re.search(r"\b(AB|A|B|O)[+-]", message, re.IGNORECASE)
    if any(k in lowered for k in ("blood", "donor", "রক্ত", "ডোনার")) or bg_match:
        blood_group = bg_match.group(0).upper() if bg_match else ""
        location = _extract_location(message)
        res = search_donors(blood_group=blood_group, division=location, limit=5)
        items = res["items"]
        if not items and location:
            res = search_donors(blood_group=blood_group, district=location, limit=5)
            items = res["items"]

        header = f"Blood Donor Search Results ({blood_group or 'All Groups'}"
        if location:
            header += f" in {location}"
        header += f" — {res['total']} synthetic demo record(s) found):"

        if not items:
            reply = (
                f"{header}\n\nNo demo donor records matched your query in our dataset. "
                "You can adjust filters or submit a blood request on the Blood Bank page."
            )
        else:
            lines = [
                f"- {d['name']} | {d['blood_group']} | {d['district']}, {d['division']} | "
                f"{'Available' if d['available'] else 'Unavailable'} (Demo record — contact hidden)"
                for d in items
            ]
            reply = (
                f"{header}\n\n"
                + "\n".join(lines)
                + f"\n\nNote: {res['note']} Open the Blood Bank page to filter further or submit a blood request."
            )
        return reply, "deterministic:blood-bank", False, "/dashboard/blood-bank"

    # 3. Doctor & Hospital deterministic search
    matched_spec = next(
        (spec for kw, spec in SPECIALTY_SYNONYMS.items() if kw in lowered),
        "",
    )
    if any(
        k in lowered
        for k in ("doctor", "specialist", "hospital", "chamber", "ডাক্তার", "হাসপাতাল", "চেম্বার")
    ) or matched_spec:
        location = _extract_location(message)
        res = search_doctors(specialization=matched_spec, location=location, page_size=5)
        items = res["items"][:5]
        hosp_res = list_hospitals(q=location if location and location.lower() != "dhaka" else "", area=location if location and location.lower() != "dhaka" else "", page_size=3)
        hosp_items = hosp_res["items"][:3]

        if not items and not hosp_items:
            reply = (
                f"No doctors or hospitals in our current dataset matched "
                f"{matched_spec or 'your criteria'}"
                f"{f' in {location}' if location else ''}.\n\n"
                "You can browse all available specialists and hospitals on the Doctor Search page."
            )
        else:
            lines = []
            for d in items:
                parts = [
                    f"- **{d['name']}** — {d.get('specialization') or 'Specialist'}",
                    f"Hospital/Chamber: {d.get('chamber') or d.get('hospital') or 'Not available'}",
                    f"Location: {d.get('address') or d.get('location') or 'Not available'}",
                    f"Visiting Hours: {d.get('visiting_hours') or 'Not available'}",
                    f"Serial/Contact: {d.get('phone') or 'Not available'}",
                ]
                lines.append(" | ".join(parts))

            hosp_lines = [
                f"- **{h['name']}** ({h.get('area') or 'Dhaka'}) — {h.get('address') or 'Not available'} "
                f"[{h.get('hospital_type') or 'Hospital'}, {h.get('imported_doctor_count', 0)} imported doctor(s)]"
                for h in hosp_items
            ]

            sections = []
            if items:
                sections.append(
                    f"Found {res['total']} doctor(s) in our imported directory"
                    f"{f' for {matched_spec}' if matched_spec else ''}"
                    f"{f' near {location}' if location else ''}:\n\n"
                    + "\n".join(lines)
                )
            if hosp_items:
                sections.append(
                    "Relevant hospitals from our directory:\n\n" + "\n".join(hosp_lines)
                )
            sections.append(
                "Note: Directory records are informational only. Live doctor availability, open hours, and appointments are not confirmed here."
            )
            reply = "\n\n".join(sections)
        return reply, "deterministic:doctors", False, "/dashboard/doctors"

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
        "Grounded MedinexaAI Directory Records (use ONLY these records if recommending doctors or hospitals; do NOT invent doctors, phone numbers, or live availability):"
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


async def generate_assistant_reply(message: str) -> tuple[str, str, bool, str | None]:
    """Returns (reply_text, mode, emergency_notice, suggested_route)."""
    is_emergency = detect_emergency(message)

    deterministic = _try_deterministic_route(message)
    if deterministic and not is_emergency:
        return deterministic

    if not _is_valid_configured_key(settings.GROQ_API_KEY):
        raise AIServiceError(
            "AI chatbot is not configured yet. Please set a valid GROQ_API_KEY in backend/.env.",
            status_code=503,
        )

    grounded_context = _build_grounded_directory_context(message)
    system_content = (
        f"{HEALTHCARE_SYSTEM_PROMPT}\n\n{grounded_context}"
        if grounded_context
        else HEALTHCARE_SYSTEM_PROMPT
    )

    client = AsyncGroq(api_key=settings.GROQ_API_KEY, timeout=25.0)
    try:
        completion = await client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": message},
            ],
            temperature=0.4,
            max_tokens=700,
        )
        reply_text = (completion.choices[0].message.content or "").strip()
        if not reply_text:
            raise AIServiceError(
                "The AI service returned an empty response. Please try again.",
                status_code=502,
            )

        if is_emergency:
            reply_text = f"{EMERGENCY_GUIDANCE}\n\n{reply_text}"

        return reply_text, f"groq:{settings.GROQ_MODEL}", is_emergency, None

    except AuthenticationError as exc:
        raise AIServiceError(
            "Groq API authentication failed. Please check that GROQ_API_KEY in backend/.env is valid.",
            status_code=503,
        ) from exc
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
        raise AIServiceError(
            "Could not connect to the Groq AI service. Please check network connectivity and try again.",
            status_code=503,
        ) from exc
    except APIStatusError as exc:
        raise AIServiceError(
            f"The Groq API returned HTTP {exc.status_code}. Check that the configured model is available to your Groq account.",
            status_code=502,
        ) from exc


def is_vision_model_configured() -> tuple[bool, str]:
    model = settings.GROQ_VISION_MODEL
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
    value = parsed.get(key)
    if not isinstance(value, list):
        raise AIServiceError(
            "The vision model returned an incomplete structured result. Please try again.",
            status_code=502,
        )
    if any(not isinstance(item, str) for item in value):
        raise AIServiceError(
            "The vision model returned an incomplete structured result. Please try again.",
            status_code=502,
        )
    return [item.strip() for item in value if item.strip()]


def _contains_bengali(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09FF" for ch in text)


async def _translate_analysis_to_bengali(
    client: AsyncGroq,
    result: dict,
) -> dict:
    """Translate an English vision analysis payload into natural Bengali without altering medical facts."""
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
        "Translate all string values in the following JSON object into clear, natural, "
        "easy-to-understand Bengali (বাংলা Unicode) suitable for ordinary Bangladeshi patients. "
        "Preserve the exact JSON structure and keys. Do NOT invent, add, or change any medical facts, "
        "diagnoses, or certainty levels. Return only valid JSON.\n\n"
        + json.dumps(payload_to_translate, ensure_ascii=False)
    )
    try:
        completion = await client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise medical-information translator from English to simple Bengali Unicode.",
                },
                {"role": "user", "content": translate_prompt},
            ],
            temperature=0.1,
            max_tokens=1200,
            response_format={"type": "json_object"},
        )
        raw = (completion.choices[0].message.content or "").strip()
        translated = json.loads(raw)
        if isinstance(translated, dict) and _contains_bengali(str(translated.get("summary", ""))):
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
) -> dict:
    """Analyze an uploaded image using a configured Groq vision-capable model in Bengali."""
    ok, model_or_msg = is_vision_model_configured()
    if not ok:
        raise AIServiceError(model_or_msg, status_code=400)

    if not _is_valid_configured_key(settings.GROQ_API_KEY):
        raise AIServiceError(
            "Groq API key is not configured. Please set a valid GROQ_API_KEY in backend/.env.",
            status_code=503,
        )

    b64_image = base64.b64encode(image_bytes).decode("ascii")
    data_url = f"data:{content_type};base64,{b64_image}"

    prompt = (
        "আপনি একজন সতর্ক ও সহানুভূতিশীল মেডিকেল তথ্য সহায়ক। প্রদত্ত ছবি এবং ব্যবহারকারীর "
        "বর্ণিত উপসর্গ একসাথে পর্যালোচনা করুন। তবে উপসর্গের বর্ণনাকে রোগীর নিজস্ব তথ্য হিসেবে ধরুন। "
        "শুধুমাত্র ছবিতে দৃশ্যমান বৈশিষ্ট্যগুলো সহজ, প্রাঞ্জল ও সাধারণ বাংলাদেশি মানুষের বোধগম্য বাংলায় (Bengali Unicode) লিখুন। "
        "ছবি দেখে কখনোই নিশ্চিত রোগ নির্ণয় (confirmed diagnosis) দাবি করবেন না বা কোনো ওষুধের ডোজ লিখবেন না। "
        "অনিশ্চয়তা স্পষ্টভাবে উল্লেখ করুন।\n\n"
        "শুধুমাত্র নিচের কী-গুলোসহ একটি বৈধ JSON অবজেক্ট রিটার্ন করুন (সব মান বাংলায় লিখুন):\n"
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
    if symptoms.strip():
        prompt += f"\n\nরোগীর বর্ণিত উপসর্গ: {symptoms.strip()}"

    client = AsyncGroq(api_key=settings.GROQ_API_KEY, timeout=30.0)
    try:
        completion = await client.chat.completions.create(
            model=model_or_msg,
            messages=[
                {
                    "role": "system",
                    "content": "আপনি সাধারণ বাংলাদেশি রোগীদের জন্য সহজ ও স্পষ্ট বাংলা ভাষায় প্রাথমিক স্বাস্থ্য তথ্য প্রদান করেন। কখনোই নিশ্চিত রোগ নির্ণয় দাবি করবেন না।",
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
            response_format={"type": "json_object"},
        )
        raw_text = (completion.choices[0].message.content or "").strip()
        if not raw_text:
            raise AIServiceError("ভিশন মডেল থেকে কোনো উত্তর পাওয়া যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।", status_code=502)

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            raise AIServiceError(
                "ভিশন মডেলের উত্তরটি সঠিকভাবে পড়া যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।",
                status_code=502,
            ) from None
        if not isinstance(parsed, dict):
            raise AIServiceError(
                "ভিশন মডেল থেকে অসম্পূর্ণ উত্তর পাওয়া গেছে। অনুগ্রহ করে আবার চেষ্টা করুন।",
                status_code=502,
            )

        summary = parsed.get("summary")
        uncertainty = parsed.get("uncertainty")
        if not isinstance(summary, str) or not summary.strip():
            raise AIServiceError(
                "ভিশন মডেল থেকে অসম্পূর্ণ উত্তর পাওয়া গেছে। অনুগ্রহ করে আবার চেষ্টা করুন।",
                status_code=502,
            )
        if not isinstance(uncertainty, str) or not uncertainty.strip():
            uncertainty = "শুধুমাত্র একটি ছবি দেখে কোনো রোগ বা সমস্যার নিশ্চিত কারণ নির্ণয় করা সম্ভব নয়।"

        emergency_warning_signs = _response_string_list(
            parsed, "emergency_warning_signs"
        )
        if detect_emergency(symptoms) and not emergency_warning_signs:
            emergency_warning_signs = [EMERGENCY_GUIDANCE_BN]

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
            else "লক্ষণ অনুযায়ী একজন চিকিৎসকের মাধ্যমে মূল্যায়ন করানো উচিত।",
            "suggested_specialist": suggested_specialist.strip()
            if isinstance(suggested_specialist, str) and suggested_specialist.strip()
            else "প্রাথমিকভাবে একজন সাধারণ চিকিৎসক (Internal Medicine) বা সংশ্লিষ্ট বিশেষজ্ঞের পরামর্শ নিন।",
            "follow_up_questions": _response_string_list(
                parsed, "follow_up_questions"
            )
            if isinstance(parsed.get("follow_up_questions"), list)
            else [],
            "uncertainty": uncertainty.strip(),
            "limitations": _response_string_list(parsed, "limitations")
            or ["ছবি দেখে মূল্যায়ন কখনোই সরাসরি ক্লিনিক্যাল পরীক্ষা বা ডাক্তারের পরামর্শের বিকল্প নয়।"],
            "first_aid_guidance": _response_string_list(
                parsed, "first_aid_guidance"
            ),
            "recommended_next_steps": _response_string_list(
                parsed, "recommended_next_steps"
            )
            or ["সঠিক মূল্যায়নের জন্য একজন নিবন্ধিত চিকিৎসকের সাথে পরামর্শ করুন।"],
            "emergency_warning_signs": emergency_warning_signs,
            "emergency_warning": (
                " ".join(emergency_warning_signs) if emergency_warning_signs else None
            ),
            "disclaimer": MEDICAL_DISCLAIMER_BN,
            "model": model_or_msg,
        }

        combined_sample = " ".join([result["summary"], *result["observations"]])
        if not _contains_bengali(combined_sample):
            result = await _translate_analysis_to_bengali(client, result)

        return result

    except AuthenticationError as exc:
        raise AIServiceError(
            "Groq API authentication failed. Please verify GROQ_API_KEY in backend/.env.",
            status_code=503,
        ) from exc
    except RateLimitError as exc:
        raise AIServiceError(
            "The Groq vision service is currently rate-limited. Please try again shortly.",
            status_code=429,
        ) from exc
    except APITimeoutError as exc:
        raise AIServiceError(
            "The Groq vision service timed out. Please try again.",
            status_code=504,
        ) from exc
    except APIConnectionError as exc:
        raise AIServiceError(
            "Could not connect to Groq for image analysis.",
            status_code=503,
        ) from exc
    except APIStatusError as exc:
        detail = str(exc).lower()
        if exc.status_code == 404 or (
            exc.status_code in (400, 422)
            and any(term in detail for term in ("model", "not found", "unsupported"))
        ):
            raise AIServiceError(
                "The configured vision model is not available for this Groq account. "
                "Check GROQ_VISION_MODEL in backend/.env and confirm the model is enabled.",
                status_code=503,
            ) from exc
        if exc.status_code in (400, 422):
            raise AIServiceError(
                "Groq could not process this image. Upload a valid JPEG, PNG, or WebP "
                "image under 5 MB and try again.",
                status_code=400,
            ) from exc
        raise AIServiceError(
            f"Groq image analysis failed (HTTP {exc.status_code}). Please try again shortly.",
            status_code=502,
        ) from exc


def format_image_analysis_markdown(result: dict) -> str:
    """Format structured vision observations into cautious patient-friendly Markdown."""
    sections: list[str] = [f"**Preliminary Visual Summary**\n\n{result['summary']}"]

    if result.get("observations"):
        obs_lines = "\n".join(f"- {item}" for item in result["observations"])
        sections.append(f"**Visible Characteristics**\n{obs_lines}")

    if result.get("possible_explanations"):
        exp_lines = "\n".join(f"- {item}" for item in result["possible_explanations"])
        sections.append(f"**Possible Explanations (Uncertain — Not a Diagnosis)**\n{exp_lines}")

    if result.get("uncertainty"):
        sections.append(f"**Uncertainty**\n{result['uncertainty']}")

    if result.get("first_aid_guidance"):
        fa_lines = "\n".join(f"- {item}" for item in result["first_aid_guidance"])
        sections.append(f"**General First-Aid Guidance**\n{fa_lines}")

    if result.get("emergency_warning_signs"):
        warning_lines = "\n".join(
            f"- {item}" for item in result["emergency_warning_signs"]
        )
        sections.append(f"**Emergency Warning Signs**\n{warning_lines}")
    elif result.get("emergency_warning"):
        sections.append(f"**Emergency Warning Signs**\n> {result['emergency_warning']}")

    if result.get("limitations"):
        lim_lines = "\n".join(f"- {item}" for item in result["limitations"])
        sections.append(f"**Important Limitations**\n{lim_lines}")

    if result.get("recommended_next_steps"):
        step_lines = "\n".join(f"- {item}" for item in result["recommended_next_steps"])
        sections.append(f"**Recommended Next Steps**\n{step_lines}")

    sections.append(f"*{result.get('disclaimer', MEDICAL_DISCLAIMER)}*")
    return "\n\n".join(sections)
