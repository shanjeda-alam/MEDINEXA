"""Runs app/pdf_worker.py for one file. At most two at once, so PDFs cannot use up the server."""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

_places = threading.BoundedSemaphore(2)
# Each waiting request holds a server thread, so only a few may wait. The rest hear "busy" at once.
_queue = threading.BoundedSemaphore(10)
TIMEOUT = 20

WHY = {
    "locked": "This PDF is locked with a password. Please remove the password and try again.",
    "broken": "This PDF could not be read. Please choose another file.",
    "long": "This PDF has more than 30 pages. Please split it.",
    "active": "This PDF contains scripts, forms or attached files, so it was refused. Please save it as a simple PDF or a photo.",
}


class UnsafePdfError(Exception):
    pass


class PdfBusyError(Exception):
    pass


def _run(data: bytes, *arguments: str) -> bytes:
    if not _queue.acquire(blocking=False):
        raise PdfBusyError
    try:
        if not _places.acquire(timeout=30):
            raise PdfBusyError
        try:
            return _work(data, *arguments)
        finally:
            _places.release()
    finally:
        _queue.release()


def _work(data: bytes, *arguments: str) -> bytes:
    try:
        # No secrets go along: the new process gets a nearly empty environment.
        keep = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "LD_LIBRARY_PATH") if k in os.environ}
        done = subprocess.run(
            [sys.executable, "-m", "app.pdf_worker", *arguments], input=data, capture_output=True,
            timeout=TIMEOUT, cwd=Path(__file__).resolve().parents[1],
            env={**keep, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}, check=False)
    except subprocess.TimeoutExpired as exc:
        raise UnsafePdfError(WHY["broken"]) from exc
    if done.returncode != 0 or not done.stdout:
        raise UnsafePdfError(WHY["broken"])
    return done.stdout


def check_pdf(data: bytes) -> dict:
    """{"pages": 2, "text": ["...", "..."]}, or a reason in plain words."""
    if not data.startswith(b"%PDF-"):
        raise UnsafePdfError(WHY["broken"])
    try:
        found = json.loads(_run(data, "check"))
    except ValueError as exc:
        raise UnsafePdfError(WHY["broken"]) from exc
    if "error" in found:
        raise UnsafePdfError(WHY.get(found["error"], WHY["broken"]))
    return found


def page_picture(data: bytes, number: int) -> bytes:
    picture = _run(data, "page", str(number))
    if not picture.startswith(b"\xff\xd8"):
        raise UnsafePdfError(WHY["broken"])
    return picture
