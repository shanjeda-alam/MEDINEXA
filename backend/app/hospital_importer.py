"""Repeatable, idempotent importer for verified doctor and hospital records."""

import asyncio
from datetime import datetime, timezone
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.config import settings
from app.data_service import get_dataset_validation_report, load_blood_bank, load_dataset
from app.database import Base, SessionLocal, engine
from app.hospital_service import search_nearby_hospitals_osm
from app.models import Doctor, DoctorHospital, Hospital


def _ensure_safe_migrations() -> None:
    """Safely add any missing columns to existing non-Supabase tables without dropping data."""
    if settings.is_postgres:
        # Supabase SQL schema is already executed by the user; do not alter or drop tables.
        return
    with engine.begin() as connection:
        inspector = inspect(connection)
        tables = set(inspector.get_table_names())
        if "hospitals" in tables:
            h_cols = {col["name"] for col in inspector.get_columns("hospitals")}
            if "district" not in h_cols:
                connection.execute(text("ALTER TABLE hospitals ADD COLUMN district VARCHAR(100) NULL"))
        if "doctors" in tables:
            d_cols = {col["name"] for col in inspector.get_columns("doctors")}
            if "image_url" not in d_cols:
                connection.execute(text("ALTER TABLE doctors ADD COLUMN image_url VARCHAR(500) NULL"))
    Base.metadata.create_all(bind=engine)


def import_hospitals_to_db(db: Session) -> dict[str, int]:
    """Idempotently import hospitals from backend/Data/hospitals.json into MySQL."""
    dataset = load_dataset()
    hospitals = dataset["hospitals"]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted = 0
    updated = 0

    for item in hospitals:
        ext_key = str(item["id"]).strip()
        existing = db.query(Hospital).filter(Hospital.external_key == ext_key).first()
        if existing is None:
            existing = Hospital(
                external_key=ext_key,
                name=item["name"],
                address=item.get("address"),
                area=item.get("area"),
                district=item.get("district"),
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
                phone=item.get("phone"),
                website=item.get("website"),
                hospital_type=item.get("hospital_type"),
                source_name="hospitals.json",
                source_url=item.get("source_url"),
                last_verified_at=now,
            )
            db.add(existing)
            inserted += 1
        else:
            existing.name = item["name"]
            if item.get("address"):
                existing.address = item["address"]
            if item.get("area"):
                existing.area = item["area"]
            if item.get("district"):
                existing.district = item["district"]
            if item.get("latitude") is not None:
                existing.latitude = item["latitude"]
            if item.get("longitude") is not None:
                existing.longitude = item["longitude"]
            if item.get("phone"):
                existing.phone = item["phone"]
            if item.get("website"):
                existing.website = item["website"]
            if item.get("hospital_type"):
                existing.hospital_type = item["hospital_type"]
            if item.get("source_url"):
                existing.source_url = item["source_url"]
            existing.last_verified_at = now
            updated += 1

    db.commit()
    return {"inserted": inserted, "updated": updated, "total": inserted + updated}


def import_doctors_to_db(db: Session) -> dict[str, int]:
    """Idempotently import deduplicated doctors from backend/Data/doctors (1).json and link hospitals."""
    dataset = load_dataset()
    doctors = dataset["doctors"]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted = 0
    updated = 0
    links_created = 0

    hospitals_by_ext_key = {
        h.external_key: h for h in db.query(Hospital).all()
    }

    for item in doctors:
        ext_key = item["external_key"]
        doc = db.query(Doctor).filter(Doctor.external_key == ext_key).first()

        chamber_addr = item.get("address") or item.get("chamber")
        if item.get("chamber") and item.get("address"):
            chamber_addr = f"{item['chamber']} — {item['address']}"

        if doc is None:
            doc = Doctor(
                external_key=ext_key,
                name=item["name"],
                specialization=item.get("specialization"),
                qualifications=item.get("qualifications"),
                department=", ".join(item.get("categories") or []) or None,
                designation=item.get("designation"),
                chamber_address=chamber_addr,
                area=item.get("location"),
                phone=item.get("phone"),
                schedule=item.get("visiting_hours"),
                profile_url=item.get("profile_url"),
                image_url=item.get("image_url"),
                source_url=item.get("source_url") or item.get("profile_url"),
                last_verified_at=now,
            )
            db.add(doc)
            db.flush()
            inserted += 1
        else:
            doc.name = item["name"]
            if item.get("specialization"):
                doc.specialization = item["specialization"]
            if item.get("qualifications"):
                doc.qualifications = item["qualifications"]
            if item.get("categories"):
                doc.department = ", ".join(item["categories"])
            if item.get("designation"):
                doc.designation = item["designation"]
            if chamber_addr:
                doc.chamber_address = chamber_addr
            if item.get("location"):
                doc.area = item["location"]
            if item.get("phone"):
                doc.phone = item["phone"]
            if item.get("visiting_hours"):
                doc.schedule = item["visiting_hours"]
            if item.get("profile_url"):
                doc.profile_url = item["profile_url"]
            if item.get("image_url"):
                doc.image_url = item["image_url"]
            if item.get("source_url"):
                doc.source_url = item["source_url"]
            doc.last_verified_at = now
            updated += 1

        # Link to matched hospitals in hospitals table
        for hid in item.get("hospital_ids") or []:
            matched_hospital = hospitals_by_ext_key.get(hid)
            if not matched_hospital:
                continue
            link = (
                db.query(DoctorHospital)
                .filter(
                    DoctorHospital.doctor_id == doc.id,
                    DoctorHospital.hospital_id == matched_hospital.id,
                )
                .first()
            )
            if link is None:
                db.add(
                    DoctorHospital(
                        doctor_id=doc.id,
                        hospital_id=matched_hospital.id,
                        hospital_name=matched_hospital.name,
                        source_url=item.get("source_url") or item.get("profile_url"),
                        last_verified_at=now,
                    )
                )
                links_created += 1
            else:
                link.last_verified_at = now

        # Also record primary workplace hospital name if not linked to a hospitals.json entry
        hosp_name = (item.get("hospital") or "").strip()
        if hosp_name and not (item.get("hospital_ids")):
            link = (
                db.query(DoctorHospital)
                .filter(
                    DoctorHospital.doctor_id == doc.id,
                    DoctorHospital.hospital_id.is_(None),
                    DoctorHospital.hospital_name == hosp_name,
                )
                .first()
            )
            if link is None:
                db.add(
                    DoctorHospital(
                        doctor_id=doc.id,
                        hospital_id=None,
                        hospital_name=hosp_name,
                        source_url=item.get("source_url") or item.get("profile_url"),
                        last_verified_at=now,
                    )
                )
                links_created += 1

    db.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "total": inserted + updated,
        "links_created": links_created,
    }


def check_blood_bank_dataset() -> dict:
    """Validate bloodBank.json and report record count (served from JSON or blood_donors table)."""
    bb = load_blood_bank()
    donors = bb.get("blood_donors") or []
    has_table = False
    try:
        with engine.connect() as conn:
            has_table = "blood_donors" in set(inspect(conn).get_table_names())
    except Exception:
        has_table = False
    return {
        "blood_bank_records_in_json": len(donors),
        "blood_donors_table_present": has_table,
    }


async def refresh_data(
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: int = 10,
) -> dict:
    _ensure_safe_migrations()
    validation = get_dataset_validation_report()
    blood_bank_status = check_blood_bank_dataset()
    with SessionLocal() as db:
        hosp_stats = import_hospitals_to_db(db)
        doc_stats = import_doctors_to_db(db)
        osm_count = 0
        if latitude is not None and longitude is not None:
            hospitals = await search_nearby_hospitals_osm(
                latitude=latitude,
                longitude=longitude,
                radius_km=radius_km,
                db=db,
            )
            osm_count = len(hospitals)
    return {
        "validation": validation,
        "blood_bank": blood_bank_status,
        "hospitals": hosp_stats,
        "doctors": doc_stats,
        "osm_hospitals_refreshed": osm_count,
    }


if __name__ == "__main__":
    summary = asyncio.run(refresh_data())
    print("Import complete:", summary)
