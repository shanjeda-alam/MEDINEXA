import math
import re
import ssl
import time
from typing import Any

import httpx
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

try:
    import truststore
except ImportError:
    truststore = None

from app.data_service import load_dataset
from app.models import Hospital

OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
ALLOWED_RADII_KM = {5, 10, 20}

_CACHE_TTL_SECONDS = 600
_NEARBY_CACHE: dict[tuple[float, float, int], tuple[float, list[dict[str, Any]]]] = {}


def _get_ssl_verify():
    if truststore is not None:
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    return True


class HospitalServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def haversine_distance_meters(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate straight-line Haversine distance in meters between two coordinates."""
    r = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return r * 2 * math.asin(min(1.0, math.sqrt(a)))


def _format_osm_address(tags: dict[str, Any]) -> str | None:
    parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
        tags.get("addr:city") or tags.get("addr:district"),
    ]
    cleaned = [str(p).strip() for p in parts if p and str(p).strip()]
    if cleaned:
        return ", ".join(cleaned)
    full = tags.get("addr:full")
    return str(full).strip() if full and str(full).strip() else None


def _normalize_hospital_type(tags: dict[str, Any]) -> str | None:
    op_type = str(tags.get("operator:type") or "").strip().lower()
    if op_type in ("government", "public"):
        return "government"
    if op_type in ("private", "ngo"):
        return "private"
    return None


def web_address(value: Any) -> str | None:
    """Anyone can edit OpenStreetMap, so only ordinary web links are kept."""
    text = str(value or "").strip()
    return text if len(text) <= 500 and re.match(r"https?://[^\s<>\"']+$", text, re.IGNORECASE) else None


def upsert_hospitals_to_db(db: Session, hospitals: list[dict[str, Any]]) -> int:
    """Idempotently store real verified hospitals without overwriting verified non-empty values."""
    count = 0
    for item in hospitals:
        ext_key = str(item.get("id") or "").strip()
        if not ext_key:
            continue
        existing = db.query(Hospital).filter(Hospital.external_key == ext_key).first()
        if existing is None:
            existing = Hospital(
                external_key=ext_key,
                name=item["name"],
                address=item.get("address"),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
                phone=item.get("phone"),
                website=item.get("website"),
                hospital_type=item.get("hospital_type"),
                source_name=item.get("source") or "OpenStreetMap",
                source_url=item.get("osm_url"),
            )
            db.add(existing)
        else:
            if item.get("name"):
                existing.name = item["name"]
            if item.get("address"):
                existing.address = item["address"]
            if item.get("phone"):
                existing.phone = item["phone"]
            if item.get("website"):
                existing.website = item["website"]
            if item.get("hospital_type"):
                existing.hospital_type = item["hospital_type"]
            if item.get("osm_url"):
                existing.source_url = item["osm_url"]
        count += 1
    db.commit()
    return count


def query_local_hospitals_within_radius(
    latitude: float,
    longitude: float,
    radius_km: int,
) -> list[dict[str, Any]]:
    """Return hospitals from hospitals.json with valid coordinates within radius_km."""
    radius_meters = radius_km * 1000
    hospitals = load_dataset()["hospitals"]
    results: list[dict[str, Any]] = []
    for h in hospitals:
        h_lat = h.get("latitude")
        h_lon = h.get("longitude")
        if not isinstance(h_lat, (int, float)) or not isinstance(h_lon, (int, float)):
            continue
        dist_m = haversine_distance_meters(latitude, longitude, float(h_lat), float(h_lon))
        if dist_m > radius_meters:
            continue
        results.append(
            {
                "id": h["id"],
                "name": h["name"],
                "latitude": float(h_lat),
                "longitude": float(h_lon),
                "address": h.get("address"),
                "phone": h.get("phone"),
                "website": h.get("website"),
                "facility_type": "hospital",
                "hospital_type": h.get("hospital_type"),
                "departments": None,
                "distance_meters": round(dist_m, 1),
                "source": "Medinexa AI Directory (hospitals.json)",
                "last_updated": h.get("last_verified"),
                "osm_url": h.get("source_url") or "https://www.openstreetmap.org/",
                "directions_url": (
                    f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car"
                    f"&route={latitude}%2C{longitude}%3B{h_lat}%2C{h_lon}"
                ),
                "google_directions_url": (
                    f"https://www.google.com/maps/dir/?api=1&origin={latitude},{longitude}"
                    f"&destination={h_lat},{h_lon}"
                ),
            }
        )
    results.sort(key=lambda item: item["distance_meters"])
    return results


def query_db_hospitals_within_radius(
    db: Session,
    latitude: float,
    longitude: float,
    radius_km: int,
) -> list[dict[str, Any]]:
    """Fallback to real hospitals previously verified and stored in the database."""
    radius_meters = radius_km * 1000
    rows = db.query(Hospital).all()
    results: list[dict[str, Any]] = []
    for row in rows:
        if row.latitude is None or row.longitude is None:
            continue
        dist_m = haversine_distance_meters(latitude, longitude, row.latitude, row.longitude)
        if dist_m > radius_meters:
            continue
        results.append(
            {
                "id": row.external_key,
                "name": row.name,
                "latitude": row.latitude,
                "longitude": row.longitude,
                "address": row.address,
                "phone": row.phone,
                "website": web_address(row.website),
                "facility_type": "hospital",
                "hospital_type": row.hospital_type,
                "departments": None,
                "distance_meters": round(dist_m, 1),
                "source": f"{row.source_name} (Cached DB)",
                "last_updated": row.last_verified_at.strftime("%Y-%m-%d")
                if row.last_verified_at
                else None,
                "osm_url": row.source_url or "https://www.openstreetmap.org/",
                "directions_url": (
                    f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car"
                    f"&route={latitude}%2C{longitude}%3B{row.latitude}%2C{row.longitude}"
                ),
                "google_directions_url": (
                    f"https://www.google.com/maps/dir/?api=1&origin={latitude},{longitude}"
                    f"&destination={row.latitude},{row.longitude}"
                ),
            }
        )
    results.sort(key=lambda item: item["distance_meters"])
    return results[:25]


async def search_nearby_hospitals_osm(
    latitude: float,
    longitude: float,
    radius_km: int = 5,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Query OpenStreetMap Overpass API mirrors with caching, truststore TLS, and DB fallback."""
    if radius_km not in ALLOWED_RADII_KM:
        raise HospitalServiceError("Search radius must be 5, 10, or 20 km.", status_code=400)

    cache_key = (round(latitude, 3), round(longitude, 3), radius_km)
    cached = _NEARBY_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    radius_meters = radius_km * 1000
    overpass_query = (
        "[out:json][timeout:12];"
        f'nwr["amenity"="hospital"](around:{radius_meters},{latitude},{longitude});'
        "out center tags 40;"
    )

    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "User-Agent": "MedinexaAI/1.0 (healthcare-hospital-discovery)",
    }

    last_error_code = 503
    last_error_msg = (
        "The map service could not be reached. Please try again shortly."
    )
    data = None

    async with httpx.AsyncClient(
        verify=_get_ssl_verify(),
        timeout=httpx.Timeout(12.0, connect=6.0),
    ) as client:
        for mirror_url in OVERPASS_MIRRORS:
            try:
                response = await client.post(
                    mirror_url,
                    data={"data": overpass_query},
                    headers=headers,
                )
            except httpx.TimeoutException:
                last_error_code = 504
                last_error_msg = (
                    "The hospital search took too long. Please try again."
                )
                continue
            except httpx.RequestError:
                last_error_code = 503
                last_error_msg = (
                    "The map service could not be reached. Please try again shortly."
                )
                continue

            if response.status_code == 429:
                last_error_code = 429
                last_error_msg = (
                    "The map service is busy. Please wait a little and try again."
                )
                continue
            if response.status_code >= 400:
                last_error_code = 502
                last_error_msg = (
                    "The map service returned an error. Please try again."
                )
                continue

            try:
                parsed = response.json()
                if isinstance(parsed, dict) and isinstance(parsed.get("elements"), list):
                    data = parsed
                    break
            except ValueError:
                last_error_code = 502
                last_error_msg = (
                    "The map service returned incomplete information. Please try again."
                )
                continue

    if data is None:
        if db is not None:
            db_fallback = await run_in_threadpool(
                query_db_hospitals_within_radius, db, latitude, longitude, radius_km)
            if db_fallback:
                return db_fallback
        local_fallback = query_local_hospitals_within_radius(latitude, longitude, radius_km)
        if local_fallback:
            return local_fallback
        raise HospitalServiceError(last_error_msg, status_code=last_error_code)

    elements = data.get("elements") or []
    hospitals: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for el in elements:
        if not isinstance(el, dict):
            continue
        tags = el.get("tags") or {}
        name = tags.get("name") or tags.get("name:en") or tags.get("name:bn")
        center = el.get("center") or {}
        lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        lon = el.get("lon") if el.get("lon") is not None else center.get("lon")

        if not name or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue

        el_type = el.get("type", "node")
        el_id = el.get("id")
        uid = f"osm-{el_type}-{el_id}"
        if uid in seen_ids:
            continue
        seen_ids.add(uid)

        dist_m = haversine_distance_meters(latitude, longitude, float(lat), float(lon))
        if dist_m > radius_meters:
            continue

        raw_spec = str(tags.get("healthcare:speciality") or tags.get("speciality") or "").strip()
        departments = (
            [s.strip() for s in raw_spec.replace(";", ",").split(",") if s.strip()]
            if raw_spec
            else None
        )

        hospitals.append(
            {
                "id": uid,
                "name": str(name).strip(),
                "latitude": float(lat),
                "longitude": float(lon),
                "address": _format_osm_address(tags),
                "phone": tags.get("phone") or tags.get("contact:phone") or None,
                "website": web_address(tags.get("website") or tags.get("contact:website")),
                "facility_type": str(tags.get("healthcare") or "hospital"),
                "hospital_type": _normalize_hospital_type(tags),
                "departments": departments,
                "distance_meters": round(dist_m, 1),
                "source": "OpenStreetMap",
                "last_updated": tags.get("check_date") or None,
                "osm_url": f"https://www.openstreetmap.org/{el_type}/{el_id}",
                "directions_url": (
                    f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car"
                    f"&route={latitude}%2C{longitude}%3B{lat}%2C{lon}"
                ),
                "google_directions_url": (
                    f"https://www.google.com/maps/dir/?api=1&origin={latitude},{longitude}"
                    f"&destination={lat},{lon}"
                ),
            }
        )

    local_matches = query_local_hospitals_within_radius(latitude, longitude, radius_km)
    existing_names = {h["name"].strip().lower() for h in hospitals}
    for lh in local_matches:
        if lh["name"].strip().lower() not in existing_names:
            hospitals.append(lh)
            existing_names.add(lh["name"].strip().lower())

    hospitals.sort(key=lambda item: item["distance_meters"])
    top_hospitals = hospitals[:25]
    if len(_NEARBY_CACHE) >= 500:
        _NEARBY_CACHE.clear()
    _NEARBY_CACHE[cache_key] = (time.monotonic(), top_hospitals)

    if db is not None and top_hospitals:
        try:
            await run_in_threadpool(upsert_hospitals_to_db, db, top_hospitals)
        except Exception:
            db.rollback()

    return top_hospitals


async def geocode_place_osm(query: str) -> list[dict[str, Any]]:
    """Geocode a manually entered area/address using OpenStreetMap Nominatim."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        raise HospitalServiceError(
            "Please type at least 2 characters to search for a place.",
            status_code=400,
        )

    headers = {
        "User-Agent": "MedinexaAI/1.0 (healthcare-location-search)",
        "Accept": "application/json",
    }
    params = {
        "q": cleaned,
        "format": "jsonv2",
        "limit": 5,
    }

    try:
        async with httpx.AsyncClient(verify=_get_ssl_verify(), timeout=10.0) as client:
            response = await client.get(NOMINATIM_URL, params=params, headers=headers)
    except httpx.TimeoutException as exc:
        raise HospitalServiceError(
            "The place search took too long. Please try again.",
            status_code=504,
        ) from exc
    except httpx.RequestError as exc:
        raise HospitalServiceError(
            "The place search could not be reached. Please try again.",
            status_code=503,
        ) from exc

    if response.status_code == 429:
        raise HospitalServiceError(
            "Too many place searches. Please try again shortly.",
            status_code=429,
        )
    if response.status_code >= 400:
        raise HospitalServiceError(
            "The place search is temporarily unavailable.",
            status_code=502,
        )

    try:
        items = response.json()
    except ValueError as exc:
        raise HospitalServiceError(
            "The place search returned an invalid answer.",
            status_code=502,
        ) from exc

    if not isinstance(items, list):
        return []

    results = []
    for item in items:
        try:
            results.append(
                {
                    "label": str(item.get("display_name") or ""),
                    "latitude": float(item["lat"]),
                    "longitude": float(item["lon"]),
                }
            )
        except (KeyError, TypeError, ValueError):
            continue
    return results
