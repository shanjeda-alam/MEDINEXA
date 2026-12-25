import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from app.config import settings

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Data"
LOWER_DATA_DIR = BASE_DIR / "data"

DOCTORS_JSON_PATH = (
    DATA_DIR / "doctors (1).json"
    if (DATA_DIR / "doctors (1).json").exists()
    else LOWER_DATA_DIR / "doctors (1).json"
)
HOSPITALS_JSON_PATH = (
    DATA_DIR / "hospitals.json"
    if (DATA_DIR / "hospitals.json").exists()
    else LOWER_DATA_DIR / "hospitals.json"
)
BLOOD_BANK_JSON_PATH = (
    DATA_DIR / "bloodBank.json"
    if (DATA_DIR / "bloodBank.json").exists()
    else LOWER_DATA_DIR / "bloodBank.json"
)

KNOWN_AREAS = (
    "Dhanmondi",
    "ধানমন্ডি",
    "Mirpur",
    "মিরপুর",
    "Uttara",
    "উত্তরা",
    "Banani",
    "বনানী",
    "Gulshan",
    "গুলশান",
    "Shahbagh",
    "শাহবাগ",
    "Mohakhali",
    "মহাখালী",
    "Agargaon",
    "আগারগাঁও",
    "Sher-e-Bangla Nagar",
    "শেরেবাংলা নগর",
    "Panthapath",
    "পান্থপথ",
    "Moghbazar",
    "মগবাজার",
    "Malibagh",
    "মালিবাগ",
    "Khilgaon",
    "খিলগাঁও",
    "Lalbagh",
    "লালবাগ",
    "Tejgaon",
    "তেজগাঁও",
    "Bakshibazar",
    "বকশীবাজার",
    "Mitford",
    "মিটফোর্ড",
    "Mugda",
    "মুগদা",
    "Kurmitola",
    "কুর্মিটোলা",
    "Baridhara",
    "বারিধারা",
    "Bashundhara",
    "বসুন্ধরা",
    "Mohammadpur",
    "মোহাম্মদপুর",
    "Badda",
    "বাড্ডা",
    "Rampura",
    "রামপুরা",
    "Motijheel",
    "মতিঝিল",
    "Shantinagar",
    "শান্তিনগর",
    "Kakrail",
    "কাকরাইল",
    "Green Road",
    "গ্রিন রোড",
    "Kalabagan",
    "কলাবাগান",
    "Dhaka",
    "ঢাকা",
)

AREA_CANONICAL_MAP = {
    "ধানমন্ডি": "Dhanmondi",
    "মিরপুর": "Mirpur",
    "উত্তরা": "Uttara",
    "বনানী": "Banani",
    "গুলশান": "Gulshan",
    "শাহবাগ": "Shahbagh",
    "মহাখালী": "Mohakhali",
    "আগারগাঁও": "Agargaon",
    "শেরেবাংলা নগর": "Sher-e-Bangla Nagar",
    "পান্থপথ": "Panthapath",
    "মগবাজার": "Moghbazar",
    "মালিবাগ": "Malibagh",
    "খিলগাঁও": "Khilgaon",
    "লালবাগ": "Lalbagh",
    "তেজগাঁও": "Tejgaon",
    "বকশীবাজার": "Bakshibazar",
    "মিটফোর্ড": "Mitford",
    "মুগদা": "Mugda",
    "কুর্মিটোলা": "Kurmitola",
    "বারিধারা": "Baridhara",
    "বসুন্ধরা": "Bashundhara",
    "মোহাম্মদপুর": "Mohammadpur",
    "বাড্ডা": "Badda",
    "রামপুরা": "Rampura",
    "মতিঝিল": "Motijheel",
    "শান্তিনগর": "Shantinagar",
    "কাকরাইল": "Kakrail",
    "গ্রিন রোড": "Green Road",
    "কলাবাগান": "Kalabagan",
    "ঢাকা": "Dhaka",
}

HOSPITAL_MATCH_PATTERNS: dict[str, tuple[str, ...]] = {
    "dhaka-nicrh": (
        "national institute of cancer research",
        "nicrh",
        "জাতীয় ক্যান্সার গবেষণা",
    ),
    "dhaka-nicvd": (
        "national institute of cardiovascular",
        "nicvd",
        "ন্যাশনাল ইনস্টিটিউট অব কার্ডিওভাসকুলার",
    ),
    "dhaka-dmch": (
        "dhaka medical college",
        "dmch",
        "ঢাকা মেডিকেল কলেজ",
    ),
    "dhaka-ssmc-mitford": (
        "sir salimullah medical college",
        "mitford hospital",
        "ssmc",
        "স্যার সলিমুল্লাহ মেডিকেল কলেজ",
        "মিটফোর্ড",
    ),
    "dhaka-shsmch": (
        "shaheed suhrawardy medical college",
        "shsmch",
        "শহীদ সোহরাওয়ার্দী মেডিকেল কলেজ",
    ),
    "dhaka-bmu-bsmmu": (
        "bangladesh medical university",
        "bangabandhu sheikh mujib medical university",
        "bsmmu",
        "pg hospital",
        "বঙ্গবন্ধু শেখ মুজিব মেডিকেল বিশ্ববিদ্যালয়",
    ),
    "dhaka-nins": (
        "national institute of neurosciences",
        "nins",
        "ন্যাশনাল ইনস্টিটিউট অব নিউরোসায়েন্সেস",
    ),
    "dhaka-nikdu": (
        "national institute of kidney diseases",
        "nikdu",
        "ন্যাশনাল ইনস্টিটিউট অব কিডনি",
    ),
    "dhaka-mugda": (
        "mugda medical college",
        "mumch",
        "মুগদা মেডিকেল কলেজ",
    ),
    "dhaka-kurmitola": (
        "kurmitola general hospital",
        "kgh",
        "কুর্মিটোলা জেনারেল হাসপাতাল",
    ),
    "dhaka-shishu": (
        "bangladesh shishu hospital",
        "dhaka shishu hospital",
        "বাংলাদেশ শিশু হাসপাতাল",
        "ঢাকা শিশু হাসপাতাল",
    ),
}

SPECIALTY_SLUG_LABELS = {
    "medicine-specialist": "Medicine Specialist",
    "gynecologist": "Gynecologist",
    "obstetrician": "Obstetrician",
    "laparoscopic-surgeon": "Laparoscopic Surgeon",
    "cardiologist": "Cardiologist",
}


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.strip()).lower()


def _infer_area_from_text(*texts: str | None) -> str:
    combined = " ".join(t for t in texts if t)
    lowered = combined.lower()
    for token in KNOWN_AREAS:
        if token.lower() in lowered:
            return AREA_CANONICAL_MAP.get(token, token)
    return "Dhaka"


def _specialty_from_url(profile_url: str | None) -> str | None:
    if not profile_url:
        return None
    slug = profile_url.rstrip("/").split("/")[-1].lower()
    if slug in SPECIALTY_SLUG_LABELS:
        return SPECIALTY_SLUG_LABELS[slug]
    return slug.replace("-", " ").title() if slug else None


def _is_qualification_line(line: str) -> bool:
    return any(
        marker in line
        for marker in ("MBBS", "এমবিবিএস", "BDS", "বিডিএস")
    )


def _parse_doctor_block(block: list[str]) -> dict:
    qualifications = block[0].strip() if len(block) >= 1 else None
    specialization_detail = None
    designation = None
    workplace_hospital = None
    chambers: list[dict] = []

    current_chamber: dict | None = None
    header_lines: list[str] = []
    in_chambers = False

    for line in block[1:]:
        if line.startswith("Chamber "):
            in_chambers = True
            if current_chamber is not None:
                chambers.append(current_chamber)
            current_chamber = {
                "chamber": line[len("Chamber "):].strip(),
                "address": None,
                "visiting_hours": None,
                "phone": None,
            }
        elif line.startswith("Address ") and current_chamber is not None:
            current_chamber["address"] = line[len("Address "):].strip()
        elif line.startswith("Visiting Hours ") and current_chamber is not None:
            current_chamber["visiting_hours"] = line[len("Visiting Hours "):].strip()
        elif line.startswith("Serial Number ") and current_chamber is not None:
            current_chamber["phone"] = line[len("Serial Number "):].strip()
        elif not in_chambers:
            header_lines.append(line)

    if current_chamber is not None:
        chambers.append(current_chamber)

    for hl in header_lines:
        if "·" in hl:
            left, right = hl.split("·", 1)
            designation = left.strip() or None
            workplace_hospital = right.strip() or None
        elif specialization_detail is None:
            specialization_detail = hl.strip() or None
        elif designation is None:
            designation = hl.strip() or None

    primary = chambers[0] if chambers else {}
    return {
        "qualifications": qualifications,
        "specialization_detail": specialization_detail,
        "designation": designation,
        "workplace_hospital": workplace_hospital,
        "chambers": chambers,
        "primary_chamber": primary.get("chamber"),
        "primary_address": primary.get("address"),
        "primary_visiting_hours": primary.get("visiting_hours"),
        "primary_phone": primary.get("phone"),
    }


def _match_hospital_ids(doctor: dict, hospitals: list[dict]) -> list[str]:
    """Match a doctor to hospitals in hospitals.json using verified patterns and aliases."""
    candidates: list[str] = []
    if doctor.get("hospital"):
        candidates.append(doctor["hospital"])
    if doctor.get("chamber"):
        candidates.append(doctor["chamber"])
    for ch in doctor.get("chambers") or []:
        if ch.get("chamber"):
            candidates.append(ch["chamber"])

    norm_candidates = [_normalize_text(c) for c in candidates if c]
    matched_ids: list[str] = []

    for h in hospitals:
        hid = h["id"]
        patterns = list(HOSPITAL_MATCH_PATTERNS.get(hid, ()))
        patterns.append(_normalize_text(h.get("name")))
        for alias in h.get("aliases") or []:
            norm_alias = _normalize_text(alias)
            if len(norm_alias) >= 4:
                patterns.append(norm_alias)

        if any(
            pat and any(pat in cand for cand in norm_candidates)
            for pat in patterns
        ):
            matched_ids.append(hid)

    return matched_ids


LISTINGS_SETTING = "doctor_listings_visible"
# What patients may see: (are listings on, keys taken down). Set at start and after each admin change.
_visibility: tuple[bool, frozenset[str]] = (True, frozenset())


BLOOD_SETTING = "blood_open"
_blood_open = False


def blood_open() -> bool:
    """For texts and the AI. Every action asks the database again."""
    return _blood_open


def blood_places() -> dict[str, list[str]]:
    """Divisions and districts. The sample donors in the same file are never used for real donors."""
    return load_blood_bank().get("divisions", {})


def refresh_visibility(db) -> None:
    from app.models import HiddenListing, SiteSetting

    global _visibility, _blood_open
    blood = db.get(SiteSetting, BLOOD_SETTING)
    _blood_open = blood is not None and blood.value is True
    setting = db.get(SiteSetting, LISTINGS_SETTING)
    hidden = frozenset(key for (key,) in db.query(HiddenListing.external_key))
    _visibility = (setting is None or setting.value is True, hidden)


def all_doctors() -> list[dict]:
    """Every imported listing, including hidden ones. For admins only."""
    return _load_full_dataset()["doctors"]


def listing_counts() -> dict:
    visible, hidden = _visibility
    doctors = all_doctors()
    taken_down = sum(d["external_key"] in hidden for d in doctors)
    return {"visible": visible, "total": len(doctors), "hidden": taken_down}


def load_dataset() -> dict:
    """The directory as patients and the AI may see it."""
    return _visible_dataset(*_visibility)


@lru_cache(maxsize=2)
def _visible_dataset(visible: bool, hidden: frozenset[str]) -> dict:
    full = _load_full_dataset()
    if visible and not hidden:
        return full
    doctors = [d for d in full["doctors"] if visible and d["external_key"] not in hidden]
    shown = {d["id"] for d in doctors}
    hospitals = []
    for hospital in full["hospitals"]:
        ids = [i for i in hospital["doctor_ids"] if i in shown]
        hospitals.append({
            **hospital, "doctor_ids": ids, "doctor_count": len(ids), "imported_doctor_count": len(ids),
        })
    return {**full, "doctors": doctors, "hospitals": hospitals}


@lru_cache(maxsize=1)
def _load_full_dataset() -> dict:
    """Load, validate, parse, and deduplicate doctors (1).json and hospitals.json."""
    hospitals: list[dict] = []
    malformed_hospitals = 0
    if HOSPITALS_JSON_PATH.exists():
        raw_hospitals = json.loads(HOSPITALS_JSON_PATH.read_text(encoding="utf-8"))
        if isinstance(raw_hospitals, list):
            seen_hids: set[str] = set()
            for item in raw_hospitals:
                if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
                    malformed_hospitals += 1
                    continue
                hid = str(item["id"]).strip()
                if hid in seen_hids:
                    continue
                seen_hids.add(hid)
                lat = item.get("latitude")
                lon = item.get("longitude")
                valid_coords = (
                    isinstance(lat, (int, float))
                    and isinstance(lon, (int, float))
                    and -90 <= float(lat) <= 90
                    and -180 <= float(lon) <= 180
                )
                hospitals.append(
                    {
                        "id": hid,
                        "name": str(item["name"]).strip(),
                        "aliases": item.get("aliases") or [],
                        "address": item.get("address") or None,
                        "area": item.get("area") or None,
                        "district": item.get("district") or "Dhaka",
                        "hospital_type": item.get("hospital_type") or None,
                        "latitude": float(lat) if valid_coords else None,
                        "longitude": float(lon) if valid_coords else None,
                        "phone": item.get("phone") or None,
                        "website": item.get("website") or None,
                        "source_url": item.get("source_url") or None,
                        "last_verified": item.get("last_verified") or None,
                    }
                )

    doctors_by_key: dict[str, dict] = {}
    stats = {
        "doctors_file_exists": DOCTORS_JSON_PATH.exists(),
        "hospitals_file_exists": HOSPITALS_JSON_PATH.exists(),
        "source_pages": 0,
        "named_entries": 0,
        "unique_doctors": 0,
        "duplicate_entries_merged": 0,
        "unnamed_blocks_skipped": 0,
        "missing_phone_count": 0,
        "hospitals_count": len(hospitals),
        "malformed_hospitals": malformed_hospitals,
    }

    if DOCTORS_JSON_PATH.exists():
        raw_pages = json.loads(DOCTORS_JSON_PATH.read_text(encoding="utf-8"))
        if isinstance(raw_pages, list):
            stats["source_pages"] = len(raw_pages)
            for page in raw_pages:
                if not isinstance(page, dict):
                    continue
                profile_url = str(page.get("profile_url") or "").strip() or None
                category_spec = _specialty_from_url(profile_url)
                details = page.get("details") or []
                if not isinstance(details, list):
                    continue

                list_idx = next(
                    (i for i, line in enumerate(details) if str(line).startswith("List of ")),
                    None,
                )
                top_idx = next(
                    (i for i, line in enumerate(details) if str(line).startswith("Top 10 ")),
                    2,
                )
                if list_idx is None:
                    continue

                names = [
                    str(n).strip()
                    for n in details[top_idx + 1 : list_idx]
                    if str(n).strip()
                ]
                after = [str(line).strip() for line in details[list_idx + 1 :] if str(line).strip()]

                blocks: list[list[str]] = []
                cur: list[str] = []
                for line in after:
                    if _is_qualification_line(line) and cur:
                        blocks.append(cur)
                        cur = [line]
                    else:
                        cur.append(line)
                if cur:
                    blocks.append(cur)

                if len(blocks) > len(names):
                    stats["unnamed_blocks_skipped"] += len(blocks) - len(names)

                for idx, name in enumerate(names):
                    if idx >= len(blocks):
                        continue
                    stats["named_entries"] += 1
                    parsed = _parse_doctor_block(blocks[idx])
                    norm_name = _normalize_text(name)
                    ext_hash = hashlib.sha1(norm_name.encode("utf-8")).hexdigest()[:12]
                    ext_key = f"doctorsindhaka:{ext_hash}"

                    spec_text = parsed["specialization_detail"] or category_spec
                    hospital_display = (
                        parsed["workplace_hospital"]
                        or parsed["primary_chamber"]
                    )
                    area = _infer_area_from_text(
                        parsed["primary_address"],
                        parsed["primary_chamber"],
                        hospital_display,
                    )

                    if ext_key in doctors_by_key:
                        stats["duplicate_entries_merged"] += 1
                        existing = doctors_by_key[ext_key]
                        if category_spec and category_spec not in existing["categories"]:
                            existing["categories"].append(category_spec)
                        if spec_text and spec_text not in (existing["specialization"] or ""):
                            existing["specialization"] = (
                                f"{existing['specialization']} · {spec_text}"
                                if existing["specialization"]
                                else spec_text
                            )
                        existing_ch_keys = {
                            (c.get("chamber"), c.get("address"))
                            for c in existing["chambers"]
                        }
                        for ch in parsed["chambers"]:
                            if (ch.get("chamber"), ch.get("address")) not in existing_ch_keys:
                                existing["chambers"].append(ch)
                        if profile_url and profile_url not in existing["source_urls"]:
                            existing["source_urls"].append(profile_url)
                        continue

                    doc_id = len(doctors_by_key) + 1
                    doc_record = {
                        "id": doc_id,
                        "external_key": ext_key,
                        "name": name,
                        "bmdc_reg": None,
                        "qualifications": parsed["qualifications"],
                        "experience": None,
                        "specialization": spec_text,
                        "categories": [category_spec] if category_spec else [],
                        "designation": parsed["designation"],
                        "hospital": hospital_display,
                        "chamber": parsed["primary_chamber"],
                        "address": parsed["primary_address"],
                        "location": area,
                        "visiting_hours": parsed["primary_visiting_hours"],
                        "phone": parsed["primary_phone"],
                        "chambers": parsed["chambers"],
                        "appointment_url": None,
                        "profile_url": profile_url,
                        "source_url": profile_url,
                        "source_urls": [profile_url] if profile_url else [],
                        "image_url": None,
                        # The import date is not a verification date.
                        "last_verified": None,
                    }
                    if not doc_record["phone"]:
                        stats["missing_phone_count"] += 1
                    doctors_by_key[ext_key] = doc_record

    doctors = list(doctors_by_key.values())
    stats["unique_doctors"] = len(doctors)

    # Link doctors to hospitals
    hosp_to_doc_ids: dict[str, list[int]] = {h["id"]: [] for h in hospitals}
    for doc in doctors:
        matched_hids = _match_hospital_ids(doc, hospitals)
        doc["hospital_ids"] = matched_hids
        for hid in matched_hids:
            if doc["id"] not in hosp_to_doc_ids[hid]:
                hosp_to_doc_ids[hid].append(doc["id"])

    for h in hospitals:
        linked_ids = hosp_to_doc_ids.get(h["id"], [])
        h["doctor_ids"] = linked_ids
        h["doctor_count"] = len(linked_ids)
        h["imported_doctor_count"] = len(linked_ids)

    return {
        "hospitals": hospitals,
        "doctors": doctors,
        "stats": stats,
    }


def get_dataset_validation_report() -> dict:
    return load_dataset()["stats"]


def _public_doctor(doctor: dict) -> dict:
    """Doctor record as shown to patients and to the AI."""
    if settings.SHOW_DOCTOR_CONTACT:
        return doctor
    return {
        **doctor,
        "phone": None,
        "visiting_hours": None,
        "chambers": [
            {**chamber, "phone": None, "visiting_hours": None}
            for chamber in doctor.get("chambers") or []
        ],
    }


def _public_doctors(doctors: list[dict]) -> list[dict]:
    return [_public_doctor(d) for d in doctors]


def load_doctors() -> tuple[list[dict], str, str]:
    dataset = load_dataset()
    return (
        dataset["doctors"],
        "https://doctorsindhaka.com/",
        "Imported from doctors (1).json and hospitals.json.",
    )


def get_doctor_by_id(doctor_id: int) -> dict | None:
    doctors = load_dataset()["doctors"]
    doctor = next((d for d in doctors if d["id"] == doctor_id), None)
    return _public_doctor(doctor) if doctor else None


def get_hospital_by_id(hospital_id: str) -> dict | None:
    hospitals = load_dataset()["hospitals"]
    return next((h for h in hospitals if h["id"] == hospital_id), None)


def get_hospital_doctors(hospital_id: str) -> list[dict]:
    dataset = load_dataset()
    doctors_by_id = {d["id"]: d for d in dataset["doctors"]}
    hosp = get_hospital_by_id(hospital_id)
    if not hosp:
        return []
    return _public_doctors(
        [doctors_by_id[did] for did in hosp.get("doctor_ids", []) if did in doctors_by_id]
    )


def list_hospitals(
    q: str = "",
    area: str = "",
    hospital_type: str = "",
    page: int = 1,
    page_size: int = 12,
) -> dict:
    dataset = load_dataset()
    hospitals = dataset["hospitals"]
    doctors_by_id = {d["id"]: d for d in dataset["doctors"]}

    q_low = q.strip().lower()
    area_low = area.strip().lower()
    type_low = hospital_type.strip().lower()

    filtered = hospitals
    if area_low:
        filtered = [
            h
            for h in filtered
            if area_low in (h.get("area") or "").lower()
            or area_low in (h.get("address") or "").lower()
        ]
    if type_low:
        filtered = [
            h
            for h in filtered
            if type_low in (h.get("hospital_type") or "").lower()
        ]
    if q_low:
        filtered = [
            h
            for h in filtered
            if q_low in h["name"].lower()
            or q_low in (h.get("area") or "").lower()
            or q_low in (h.get("address") or "").lower()
            or any(q_low in str(a).lower() for a in h.get("aliases") or [])
            or any(
                q_low in (doctors_by_id[did].get("name") or "").lower()
                for did in h.get("doctor_ids", [])
                if did in doctors_by_id
            )
        ]

    total = len(filtered)
    safe_page_size = max(1, min(page_size, 50))
    total_pages = max(1, (total + safe_page_size - 1) // safe_page_size)
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * safe_page_size

    return {
        "items": filtered[start : start + safe_page_size],
        "total": total,
        "page": safe_page,
        "page_size": safe_page_size,
        "total_pages": total_pages,
        "areas": sorted({h["area"] for h in hospitals if h.get("area")}),
        "categories": sorted({h["hospital_type"] for h in hospitals if h.get("hospital_type")}),
    }


def search_doctors(
    q: str = "",
    branch: str = "",
    specialization: str = "",
    location: str = "",
    scope: str = "",
    page: int = 1,
    page_size: int = 50,
) -> dict:
    dataset = load_dataset()
    doctors = dataset["doctors"]
    hospitals = dataset["hospitals"]

    branches = sorted({d["hospital"] for d in doctors if d.get("hospital")})
    specializations = sorted(
        {
            cat
            for d in doctors
            for cat in (d.get("categories") or [])
            if cat
        }
    )

    filtered = doctors
    if branch:
        b_low = branch.strip().lower()
        if branch.startswith("dhaka-"):
            filtered = [d for d in filtered if branch in (d.get("hospital_ids") or [])]
        else:
            filtered = [
                d
                for d in filtered
                if b_low in (d.get("hospital") or "").lower()
                or b_low in (d.get("chamber") or "").lower()
            ]

    if specialization:
        s_low = specialization.strip().lower()
        filtered = [
            d
            for d in filtered
            if s_low in (d.get("specialization") or "").lower()
            or s_low in (d.get("designation") or "").lower()
            or any(s_low in cat.lower() for cat in (d.get("categories") or []))
        ]

    if location:
        l_low = location.strip().lower()
        filtered = [
            d
            for d in filtered
            if l_low in (d.get("location") or "").lower()
            or l_low in (d.get("address") or "").lower()
            or l_low in (d.get("hospital") or "").lower()
            or l_low in (d.get("chamber") or "").lower()
        ]

    if q:
        q_low = q.strip().lower()
        filtered = [
            d
            for d in filtered
            if any(
                q_low in (d.get(field) or "").lower()
                for field in (
                    "name",
                    "qualifications",
                    "specialization",
                    "designation",
                    "hospital",
                    "chamber",
                    "address",
                    "location",
                )
            )
        ]

    total = len(filtered)
    safe_page_size = max(1, min(page_size, 100))
    total_pages = max(1, (total + safe_page_size - 1) // safe_page_size)
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * safe_page_size

    return {
        "items": _public_doctors(filtered[start : start + safe_page_size]),
        "total": total,
        "page": safe_page,
        "page_size": safe_page_size,
        "total_pages": total_pages,
        "branches": branches,
        "specializations": specializations,
        "source_url": "https://doctorsindhaka.com/",
        "source_note": (
            f"Loaded {len(doctors)} unique doctors from doctors (1).json "
            f"and {len(hospitals)} hospitals from hospitals.json."
        ),
    }


def search_dhaka_directory(
    q: str = "",
    hospital_id: str = "",
    branch: str = "",
    area: str = "",
    specialization: str = "",
    hospital_type: str = "",
    page: int = 1,
    page_size: int = 6,
    doctor_page: int = 1,
    doctor_page_size: int = 12,
) -> dict:
    dataset = load_dataset()
    hospitals = dataset["hospitals"]
    doctors = dataset["doctors"]
    doctors_by_id = {d["id"]: d for d in doctors}

    hospital_options = [
        {
            "id": h["id"],
            "name": h["name"],
            "area": h.get("area"),
            "doctor_count": h["imported_doctor_count"],
        }
        for h in sorted(hospitals, key=lambda item: item["name"])
    ]
    areas = sorted({h["area"] for h in hospitals if h.get("area")})
    categories = sorted({h["hospital_type"] for h in hospitals if h.get("hospital_type")})
    specializations = sorted(
        {
            cat
            for d in doctors
            for cat in (d.get("categories") or [])
            if cat
        }
    )

    q_low = q.strip().lower()
    branch_low = branch.strip().lower()
    area_low = area.strip().lower()
    spec_low = specialization.strip().lower()
    type_low = hospital_type.strip().lower()

    filtered_hospitals = hospitals
    if hospital_id:
        filtered_hospitals = [h for h in filtered_hospitals if h["id"] == hospital_id]
    elif branch_low:
        filtered_hospitals = [
            h
            for h in filtered_hospitals
            if branch_low in h["name"].lower()
            or any(branch_low in str(a).lower() for a in h.get("aliases") or [])
        ]

    if area_low:
        filtered_hospitals = [
            h
            for h in filtered_hospitals
            if area_low in (h.get("area") or "").lower()
            or area_low in (h.get("address") or "").lower()
        ]

    if type_low:
        filtered_hospitals = [
            h
            for h in filtered_hospitals
            if type_low in (h.get("hospital_type") or "").lower()
        ]

    if spec_low:
        filtered_hospitals = [
            h
            for h in filtered_hospitals
            if any(
                spec_low in (doctors_by_id[did].get("specialization") or "").lower()
                or any(spec_low in c.lower() for c in doctors_by_id[did].get("categories") or [])
                for did in h.get("doctor_ids", [])
                if did in doctors_by_id
            )
        ]

    if q_low:
        filtered_hospitals = [
            h
            for h in filtered_hospitals
            if q_low in h["name"].lower()
            or q_low in (h.get("area") or "").lower()
            or q_low in (h.get("address") or "").lower()
            or any(q_low in str(a).lower() for a in h.get("aliases") or [])
            or any(
                q_low in (doctors_by_id[did].get("name") or "").lower()
                or q_low in (doctors_by_id[did].get("specialization") or "").lower()
                for did in h.get("doctor_ids", [])
                if did in doctors_by_id
            )
        ]

    total_hospitals = len(filtered_hospitals)
    safe_page_size = max(1, min(page_size, 50))
    total_pages = max(1, (total_hospitals + safe_page_size - 1) // safe_page_size)
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * safe_page_size
    paged_hospitals = filtered_hospitals[start : start + safe_page_size]

    # Filter doctors
    filtered_doctors = doctors
    if hospital_id:
        filtered_doctors = [
            d for d in filtered_doctors if hospital_id in (d.get("hospital_ids") or [])
        ]
    elif branch_low:
        matching_hids = {
            h["id"]
            for h in hospitals
            if branch_low in h["name"].lower()
            or any(branch_low in str(a).lower() for a in h.get("aliases") or [])
        }
        filtered_doctors = [
            d
            for d in filtered_doctors
            if bool(set(d.get("hospital_ids") or []) & matching_hids)
            or branch_low in (d.get("hospital") or "").lower()
            or branch_low in (d.get("chamber") or "").lower()
        ]

    if area_low:
        filtered_doctors = [
            d
            for d in filtered_doctors
            if area_low in (d.get("location") or "").lower()
            or area_low in (d.get("address") or "").lower()
            or area_low in (d.get("chamber") or "").lower()
            or area_low in (d.get("hospital") or "").lower()
        ]

    if spec_low:
        filtered_doctors = [
            d
            for d in filtered_doctors
            if spec_low in (d.get("specialization") or "").lower()
            or spec_low in (d.get("designation") or "").lower()
            or any(spec_low in c.lower() for c in (d.get("categories") or []))
        ]

    if q_low:
        filtered_doctors = [
            d
            for d in filtered_doctors
            if any(
                q_low in (d.get(field) or "").lower()
                for field in (
                    "name",
                    "qualifications",
                    "specialization",
                    "designation",
                    "hospital",
                    "chamber",
                    "address",
                    "location",
                )
            )
        ]

    total_doctors = len(filtered_doctors)
    safe_doc_size = max(1, min(doctor_page_size, 50))
    doctor_total_pages = max(1, (total_doctors + safe_doc_size - 1) // safe_doc_size)
    safe_doc_page = max(1, min(doctor_page, doctor_total_pages))
    doc_start = (safe_doc_page - 1) * safe_doc_size
    paged_doctors = filtered_doctors[doc_start : doc_start + safe_doc_size]

    return {
        "hospitals": paged_hospitals,
        "total_hospitals": total_hospitals,
        "page": safe_page,
        "page_size": safe_page_size,
        "total_pages": total_pages,
        "doctors": _public_doctors(paged_doctors),
        "total_doctors": total_doctors,
        "doctor_page": safe_doc_page,
        "doctor_page_size": safe_doc_size,
        "doctor_total_pages": doctor_total_pages,
        "hospital_options": hospital_options,
        "areas": areas,
        "categories": categories,
        "specializations": specializations,
    }


@lru_cache(maxsize=1)
@lru_cache(maxsize=1)
def load_blood_bank() -> dict:
    if not BLOOD_BANK_JSON_PATH.exists():
        return {
            "note": "Blood donor dataset not found.",
            "blood_groups": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
            "divisions": {},
            "blood_donors": [],
        }
    return json.loads(BLOOD_BANK_JSON_PATH.read_text(encoding="utf-8"))


def search_donors(
    blood_group: str = "",
    division: str = "",
    district: str = "",
    area: str = "",
    q: str = "",
    limit: int = 60,
) -> dict:
    data = load_blood_bank()
    donors = data.get("blood_donors", [])

    filtered = donors
    if blood_group:
        bg = blood_group.strip().upper()
        filtered = [d for d in filtered if (d.get("blood_group") or "").upper() == bg]

    if division:
        div_low = division.strip().lower()
        filtered = [
            d for d in filtered if div_low in (d.get("division") or "").lower()
        ]

    if district:
        dist_low = district.strip().lower()
        filtered = [
            d for d in filtered if dist_low in (d.get("district") or "").lower()
        ]

    if area:
        area_low = area.strip().lower()
        filtered = [d for d in filtered if area_low in (d.get("area") or "").lower()]

    if q:
        q_low = q.strip().lower()
        filtered = [d for d in filtered if q_low in (d.get("name") or "").lower()]

    total = len(filtered)
    safe_items = []
    for d in filtered[:limit]:
        is_demo = bool(d.get("is_demo", True))
        is_verified = bool(d.get("is_verified", False))
        contact_authorized = bool(not is_demo and is_verified and d.get("phone"))
        safe_items.append(
            {
                "id": d.get("id"),
                "name": d.get("name"),
                "blood_group": d.get("blood_group"),
                "division": d.get("division"),
                "district": d.get("district"),
                "area": d.get("area"),
                "available": bool(d.get("available", False)),
                "last_donation_date": d.get("last_donation_date"),
                "is_verified": is_verified,
                "is_demo": is_demo,
                "contact_authorized": contact_authorized,
                "contact": d.get("phone") if contact_authorized else None,
            }
        )

    return {
        "items": safe_items,
        "total": total,
        "blood_groups": data.get("blood_groups", []),
        "divisions": data.get("divisions", {}),
        "note": data.get("note", "Synthetic demo records only. These are NOT real donors."),
    }
