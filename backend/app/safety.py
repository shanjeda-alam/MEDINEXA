"""Deterministic safety checks that must work even when the AI provider is down.

The phrase lists and wording need review by a qualified clinician.
"""

import re
import unicodedata

SELF_HARM = "self_harm"
MEDICAL = "medical"

_APOSTROPHES = dict.fromkeys(map(ord, "\u2018\u2019\u02bc\u0060\u00b4\uff07"), "'")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_APOSTROPHES).translate(_BN_DIGITS)
    text = re.sub("[\u200b-\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def contains_bengali(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09ff" for ch in text)


def _latin(*patterns: str) -> re.Pattern:
    return re.compile(r"(?<![a-z])(?:" + "|".join(patterns) + r")(?![a-z])")


_SELF_HARM_EN = _latin(
    r"suicid(?:e|al)",
    r"kill(?:ing)? my ?self",
    r"end(?:ing)? my (?:own )?life",
    r"tak(?:e|ing) my own life",
    r"(?:want|wanna|going|ready|wish)(?: to| i could)? die",
    r"wish i (?:was|were) dead",
    r"better off dead",
    r"don'?t want to (?:live|be alive)(?: any ?more)?",
    r"no reason to live",
    r"hurt(?:ing)? my ?self",
    r"harm(?:ing)? my ?self",
    r"self[- ]harm(?:ing)?",
)
_SELF_HARM_BANGLISH = _latin(
    r"attoh?ott?ya",
    r"atto?hotta",
    r"(?:ami )?more jete (?:chai|chacchi|iccha)",
    r"morte (?:chai|chacchi|iccha)",
    r"bachte (?:chai|icch?a kore?) na",
    r"nijeke (?:shesh|sesh|mere)",
)
_SELF_HARM_BN = (
    "আত্মহত্যা", "আত্নহত্যা", "মরে যেতে চাই", "মরতে চাই", "মরে যেতে ইচ্ছা", "মরে যেতে ইচ্ছে",
    "মরতে ইচ্ছা", "মরতে ইচ্ছে", "বাঁচতে চাই না", "বাচতে চাই না", "বাঁচতে ইচ্ছা করে না",
    "বাঁচতে ইচ্ছে করে না", "নিজেকে শেষ", "নিজের জীবন শেষ", "নিজেকে মেরে",
)

_MEDICAL_EN = _latin(
    r"chest (?:pain|pressure|tightness)",
    r"pain in (?:my |the |his |her )?chest",
    r"chest (?:is )?(?:hurts?|hurting)",
    r"(?:can'?t|cannot|can not|unable to|couldn'?t|struggling to|trouble|hard to|difficult to) breath?(?:e|ing)?",
    r"(?:short|shortness) of breath",
    r"difficulty (?:in )?breathing",
    r"not breathing",
    r"stopped breathing",
    r"chok(?:ing|ed)",
    r"(?:severe|heavy|uncontrolled) bleeding",
    r"bleeding (?:heavily|a lot|badly)",
    r"(?:bleeding|blood) (?:won'?t|will not|does not|doesn'?t) stop",
    r"(?:cough|spit|vomit|throw)(?:ing|s|ed)?(?: up)? blood",
    r"pregnant(?: \w+){0,4} bleeding",
    r"bleeding(?: \w+){0,4} pregnan(?:t|cy)",
    r"unconscious",
    r"unresponsive",
    r"passed out",
    r"won'?t wake up",
    r"stroke",
    r"(?:face|mouth) (?:is |was )?(?:droop(?:ing|s|ed)?|twisted)",
    r"slurr(?:ed|ing)(?: \w+)?",
    r"speech (?:is |was )?slurred",
    r"sudden (?:weakness|numbness)",
    r"heart attack",
    r"seizures?",
    r"convulsions?",
    r"overdos(?:e|ed|ing)",
    r"(?:took|taken|swallowed|ate|drank)(?: \w+){0,3} (?:too many|too much|poison|pesticide|bleach)(?: \w+){0,2}",
    r"poison(?:ed|ing)",
    r"snake ?bite",
    r"bitten by a snake",
    r"anaphyla(?:xis|ctic)",
    r"(?:throat|tongue) (?:is )?(?:swelling|swollen|closing)",
)
_MEDICAL_BANGLISH = _latin(
    r"buke? (?:onek |khub |prochondo |tibro )?(?:betha|batha|byatha|chap)",
    r"buk (?:betha|batha|byatha)",
    r"sh?w?ash? ?kosh?to",
    r"(?:sh?w?ash?|nissh?ash?|nishash|dom) (?:nite|nita) (?:parch?h?i na|partesi na|partechi na|kosh?to)",
    r"dom bondho",
    r"o?ggan (?:hoye|hoe|hoya)",
    r"onek rokto",
    r"rokto (?:pora )?(?:bondho|thamche|thamtese) (?:hocche |hochhe |hoche )?na",
    r"khichuni",
    r"bish kheye",
)
_MEDICAL_BN = (
    "বুকে ব্যথা", "বুকে ব্যাথা", "বুক ব্যথা", "বুক ব্যাথা", "বুকে চাপ", "বুকে প্রচণ্ড ব্যথা",
    "বুকে প্রচন্ড ব্যথা", "বুকে তীব্র ব্যথা", "বুকে খুব ব্যথা", "বুকে অনেক ব্যথা",
    "শ্বাসকষ্ট", "শ্বাস কষ্ট", "শ্বাস নিতে কষ্ট", "শ্বাস নিতে পার", "নিঃশ্বাস নিতে", "দম বন্ধ",
    "দম নিতে", "অজ্ঞান", "জ্ঞান হারি", "প্রচুর রক্ত", "অনেক রক্ত", "রক্তপাত বন্ধ",
    "রক্ত বন্ধ হচ্ছে না", "রক্ত পড়া বন্ধ", "রক্তবমি", "রক্ত বমি", "কাশির সাথে রক্ত",
    "কাশির সঙ্গে রক্ত", "খিঁচুনি", "খিচুনি", "স্ট্রোক", "হার্ট অ্যাটাক", "হার্ট এটাক",
    "মুখ বেঁকে", "মুখ বাঁকা", "কথা জড়িয়ে", "বিষ খে", "সাপে কাম", "সাপে কেটে",
    "অনেকগুলো ঘুমের", "বেশি ঘুমের ওষুধ", "অতিরিক্ত ঘুমের",
)

_BP_WORD = re.compile(r"\bbp\b|pressure|প্রেসার|প্রেশার|রক্তচাপ|preshar|presar")
_BP_READING = re.compile(r"(?<!\d)(\d{2,3})\s*(?:/|by|over|-)\s*(\d{2,3})(?!\d)")


def _norm_all(items: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(normalize(i) for i in items)


_SELF_HARM_BN = _norm_all(_SELF_HARM_BN)
_MEDICAL_BN = _norm_all(_MEDICAL_BN)


def _dangerous_blood_pressure(text: str) -> bool:
    if not _BP_WORD.search(text):
        return False
    for high, low in _BP_READING.findall(text):
        systolic, diastolic = int(high), int(low)
        if systolic > diastolic and 60 <= systolic <= 300 and (systolic >= 180 or diastolic >= 120):
            return True
    return False


def classify_emergency(message: str) -> str | None:
    text = normalize(message)
    if (
        _SELF_HARM_EN.search(text)
        or _SELF_HARM_BANGLISH.search(text)
        or any(p in text for p in _SELF_HARM_BN)
    ):
        return SELF_HARM
    if (
        _MEDICAL_EN.search(text)
        or _MEDICAL_BANGLISH.search(text)
        or any(p in text for p in _MEDICAL_BN)
        or _dangerous_blood_pressure(text)
    ):
        return MEDICAL
    return None


MEDICAL_EN = (
    "URGENT SAFETY NOTICE: What you describe could be a medical emergency. "
    "Please call 999 (Bangladesh) or your local emergency number now, or go to the nearest "
    "hospital emergency department. Do not wait for an online answer. If you can, "
    "ask someone to stay with you."
)
MEDICAL_BN = (
    "জরুরি সতর্কতা: আপনার বর্ণনা করা লক্ষণ জরুরি অবস্থার ইঙ্গিত হতে পারে। দেরি না করে এখনই ৯৯৯ নম্বরে "
    "কল করুন অথবা নিকটস্থ হাসপাতালের জরুরি বিভাগে যান। অনলাইনে উত্তরের জন্য অপেক্ষা করবেন না। "
    "সম্ভব হলে কাউকে আপনার পাশে থাকতে বলুন।"
)
SELF_HARM_EN = (
    "I'm really sorry you're going through this, and I'm glad you said it. You deserve support "
    "from a real person right now.\n\n"
    "- **If you are in immediate danger,** or have already hurt yourself, call **999** or go to the "
    "nearest hospital emergency department now.\n"
    "- **To talk to someone:** Kaan Pete Roi, an emotional support helpline in Bangladesh, "
    "**09612-119911**. Its lines are listed as open 3:00 pm to 3:00 am. If no one answers, call 999.\n"
    "- **Please tell someone you trust** how you feel, and ask them to stay with you.\n\n"
    "I'm an AI assistant and cannot keep you safe on my own, but these people can help."
)
SELF_HARM_BN = (
    "আপনি এত কষ্টের মধ্যে আছেন জেনে সত্যিই খারাপ লাগছে, আর কথাটি বলেছেন এটা খুব গুরুত্বপূর্ণ। এই মুহূর্তে "
    "আপনার পাশে একজন মানুষের সহায়তা দরকার।\n\n"
    "- **এখনই বিপদে থাকলে** বা নিজের ক্ষতি করে ফেললে **৯৯৯** নম্বরে কল করুন অথবা নিকটস্থ হাসপাতালের জরুরি বিভাগে যান।\n"
    "- **কারও সাথে কথা বলতে:** কান পেতে রই (মানসিক সহায়তা হেল্পলাইন), **০৯৬১২-১১৯৯১১**। "
    "সময়: বিকাল ৩টা থেকে রাত ৩টা। কেউ ফোন না ধরলে ৯৯৯ নম্বরে কল করুন।\n"
    "- **বিশ্বস্ত কাউকে** এখনই জানান এবং তাকে আপনার সাথে থাকতে বলুন।\n\n"
    "আমি একটি এআই সহকারী, একা আপনাকে নিরাপদ রাখতে পারব না, তবে তারা সাহায্য করতে পারবেন।"
)


def emergency_guidance(kind: str, message: str, language: str = "en") -> str:
    """Guidance in the chosen language, plus the language the user wrote in when it differs."""
    en, bn = (SELF_HARM_EN, SELF_HARM_BN) if kind == SELF_HARM else (MEDICAL_EN, MEDICAL_BN)
    text = normalize(message)
    wrote_bangla = bool(
        contains_bengali(message) or _SELF_HARM_BANGLISH.search(text) or _MEDICAL_BANGLISH.search(text)
    )
    if language == "bn":
        return bn if wrote_bangla or not re.search("[a-z]{3}", text) else f"{bn}\n\n{en}"
    return f"{bn}\n\n{en}" if wrote_bangla else en


# --- Directory intent: only answer with listings when the user asks to FIND someone. ---
_FIND = re.compile(
    r"(?<![a-z])(?:find|search|show me|list|looking for|near me|nearby|nearest|best|recommend|suggest|"
    r"where (?:can|is|are|do)|which (?:doctor|specialist|hospital)|(?<!do )(?<!should )i need an?|"
    r"khuj\w*|khoj\w*|dekhao|kothay|lagbe|dorkar|kon (?:doctor|daktar|hospital))(?![a-z])"
    r"|খুঁজ|খুজ|দেখাও|দেখান|কোথায়|কাছাকাছি|দরকার|লাগবে|তালিকা|কোন ডাক্তার"
)
_CARE_NOUN = re.compile(
    r"(?<![a-z])(?:doctors?|daktar|specialists?|hospitals?|clinics?|chambers?|cardiologists?|"
    r"gyna?ecologists?|obstetricians?|surgeons?)(?![a-z])|ডাক্তার|হাসপাতাল|চেম্বার|বিশেষজ্ঞ|ক্লিনিক"
)
_DONOR_NOUN = re.compile(r"(?<![a-z])(?:donors?|blood bank)(?![a-z])|ডোনার|রক্তদাতা|ব্লাড ব্যাংক")
_BLOOD_WORD = re.compile(r"(?<![a-z])(?:blood|rokto)(?![a-z])|রক্ত|ব্লাড")
_NEED_BLOOD = re.compile(
    r"(?<!do i )need (?:some |urgent )?(?:[\dabo+-]+ )?(?:bags? of |units? of )?blood(?! (?:test|report|pressure|sugar|thinner|work|count))"
    r"|rokto (?:lagbe|dorkar)|রক্ত (?:লাগবে|দরকার)"
)
BLOOD_GROUP = re.compile(r"(?<![a-z0-9])(ab|a|b|o) ?(\+|-|positive|negative)(?![a-z0-9])")


def blood_group_in(text: str) -> str:
    match = BLOOD_GROUP.search(text)
    if not match:
        return ""
    return match.group(1).upper() + ("+" if match.group(2) in ("+", "positive") else "-")


_AMBULANCE = re.compile(r"\bambulances?\b|\bembulance\b|অ্যাম্বুলেন্স|এ্যাম্বুলেন্স|এম্বুলেন্স|আম্বুলেন্স", re.I)


def wants_ambulance(message: str) -> bool:
    return bool(_AMBULANCE.search(normalize(message)))


def wants_donor(message: str) -> bool:
    text = normalize(message)
    finding, group = bool(_FIND.search(text)), blood_group_in(text)
    if _NEED_BLOOD.search(text):
        return True
    if _DONOR_NOUN.search(text):
        return finding or (bool(group) and len(text.split()) <= 6) or len(text.split()) <= 2
    return bool(_BLOOD_WORD.search(text) and group and finding)


def wants_care_directory(message: str) -> bool:
    text = normalize(message)
    if not _CARE_NOUN.search(text):
        return False
    return bool(_FIND.search(text)) or len(text.split()) <= 3


_IMAGE_PAGE = re.compile(
    r"image analysis|image processing|"
    r"(?:upload|analy[sz]e|check|open)(?: \w+){0,2} (?:image|photo|picture|x-?ray)s?(?![a-z])|"
    r"ছবি (?:আপলোড|বিশ্লেষণ)"
)


def wants_image_page(message: str) -> bool:
    return bool(_IMAGE_PAGE.search(normalize(message)))
