"""Medical records: checked, encrypted, and kept in the private database. There is no public link or bucket.

Losing RECORDS_ENCRYPTION_KEY makes every record, lab reading and prescription unreadable for good.
"""

import base64
import json
import os
import socket
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SiteSetting
from app.security import utc_now

KEY_CHECK = "records_key_check"


class RecordUnreadable(Exception):
    pass


class ScannerError(Exception):
    pass


def seal(data: bytes, *place) -> bytes:
    """`place` ties the data to its owner and row, so nobody can swap one row's content for another's."""
    nonce = os.urandom(12)
    return nonce + AESGCM(settings.records_key).encrypt(nonce, data, _tag(place))


def unseal(blob: bytes, *place) -> bytes:
    blob = bytes(blob)
    try:
        return AESGCM(settings.records_key).decrypt(blob[:12], blob[12:], _tag(place))
    except (InvalidTag, ValueError, TypeError, RuntimeError) as exc:  # RuntimeError: the key was removed
        raise RecordUnreadable from exc


def _tag(place) -> bytes:
    return ("medinexa-records:" + ":".join(str(p) for p in place)).encode()


def seal_json(value, *place) -> bytes:
    return seal(json.dumps(value, ensure_ascii=False, default=str).encode(), *place)


def unseal_json(blob: bytes, *place):
    return json.loads(unseal(blob, *place))


def check_key(db: Session) -> None:
    """Refuse to start with another key than the one in use, or new and old records would be mixed."""
    if not settings.records_enabled:
        return
    saved = db.get(SiteSetting, KEY_CHECK)
    if saved is None:
        db.add(SiteSetting(key=KEY_CHECK, value=base64.b64encode(seal(b"ok", KEY_CHECK)).decode(), updated_at=utc_now()))
        db.commit()
        return
    try:
        unseal(base64.b64decode(str(saved.value)), KEY_CHECK)
    except RecordUnreadable as exc:
        raise RuntimeError(
            "RECORDS_ENCRYPTION_KEY is not the key that was used before. Put the old key back. "
            "With another key, existing medical records cannot be opened."
        ) from exc


def scan(data: bytes) -> bool:
    """True when the scanner finds nothing. Without a scanner the other checks still apply.

    With a scanner set, a file is refused when it cannot be scanned.
    """
    if not settings.CLAMAV_HOST:
        return True
    try:
        with socket.create_connection((settings.CLAMAV_HOST, settings.CLAMAV_PORT), timeout=20) as link:
            link.sendall(b"zINSTREAM\0")
            for start in range(0, len(data), 65536):
                part = data[start:start + 65536]
                link.sendall(struct.pack("!I", len(part)) + part)
            link.sendall(struct.pack("!I", 0))
            answer = b""
            while not answer.endswith(b"\0") and len(answer) < 4096:
                piece = link.recv(1024)
                if not piece:
                    break
                answer += piece
    except OSError as exc:
        raise ScannerError from exc
    answer = answer.rstrip(b"\0").strip()
    if answer.endswith(b" OK"):
        return True
    if answer.endswith(b"FOUND"):
        return False
    raise ScannerError
