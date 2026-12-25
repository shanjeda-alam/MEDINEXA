"""Verification documents: checked, cleaned, encrypted, and kept only as long as needed.

They live in the private database, not in a public folder, and there is no link to them.
Losing DOCUMENT_ENCRYPTION_KEY makes stored documents unreadable for good.
"""

import os
from datetime import timedelta

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app import audit
from app.config import settings
from app.models import DoctorDocument, DoctorProfile
from app.security import utc_now

KINDS = ("bmdc_certificate", "degree", "identity")
KEEP_AFTER_DECISION = timedelta(days=30)
KEEP_UNFINISHED = timedelta(days=90)


class DocumentUnreadable(Exception):
    pass


def _owner(user_id: int, kind: str) -> bytes:
    # Ties the file to its owner and kind, so a row cannot be swapped for another.
    return f"doctor-document:{user_id}:{kind}".encode()


def encrypt(data: bytes, user_id: int, kind: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(settings.document_key).encrypt(nonce, data, _owner(user_id, kind))


def decrypt(document: DoctorDocument) -> bytes:
    blob = bytes(document.encrypted)
    try:
        return AESGCM(settings.document_key).decrypt(blob[:12], blob[12:], _owner(document.user_id, document.kind))
    except (InvalidTag, ValueError, TypeError, RuntimeError) as exc:  # RuntimeError: the key was removed
        raise DocumentUnreadable from exc


def purge_old(db: Session) -> int:
    """Delete documents that are no longer needed. Runs at start, daily, and when an admin opens the queue."""
    decided, unfinished = utc_now() - KEEP_AFTER_DECISION, utc_now() - KEEP_UNFINISHED
    ids = [
        row.id
        for row in db.query(DoctorDocument.id)
        .join(DoctorProfile, DoctorProfile.user_id == DoctorDocument.user_id)
        .filter(or_(
            and_(DoctorProfile.status.in_(("rejected", "revoked")), DoctorProfile.reviewed_at < decided),
            and_(DoctorProfile.status == "approved", DoctorProfile.reviewed_at < decided,
                 DoctorDocument.kind == "identity"),
            and_(DoctorProfile.status == "draft", DoctorProfile.updated_at < unfinished),
        ))
    ]
    if ids:
        db.query(DoctorDocument).filter(DoctorDocument.id.in_(ids)).delete(synchronize_session=False)
        audit.record(db, "doctor.documents_expired", target_type="documents", target_id=None, count=len(ids))
        db.commit()
    return len(ids)
