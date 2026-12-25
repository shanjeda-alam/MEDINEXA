import io

import pytest
from PIL import Image, PngImagePlugin

import app.main as main
from app.config import settings
from app.image_safety import MAX_OUTPUT_BYTES, UnsafeImageError, sanitize_image


def photo(fmt="JPEG", size=(300, 200), gps=True, orientation=1, mode="RGB"):
    image = Image.new(mode, size, "red")
    exif = Image.Exif()
    exif[0x010F], exif[0x0112] = "SecretCameraMaker", orientation
    if gps:
        exif.get_ifd(0x8825).update({1: "N", 2: (23.0, 44.0, 46.0), 3: "E", 4: (90.0, 22.0, 27.0)})
    extra = {}
    if fmt == "PNG":
        extra["pnginfo"] = PngImagePlugin.PngInfo()
        extra["pnginfo"].add_text("Location", "SecretPlace")
    if fmt == "JPEG":
        extra["comment"] = b"SecretComment"
    if fmt in ("JPEG", "WEBP"):
        extra["xmp"] = b"<x:xmpmeta>SecretXmp</x:xmpmeta>"
    out = io.BytesIO()
    image.save(out, fmt, exif=exif, icc_profile=b"SecretProfile", **extra)
    return out.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_all_metadata_is_removed(fmt):
    original = photo(fmt)
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825)  # the test photo really has GPS
    clean = sanitize_image(original)
    result = Image.open(io.BytesIO(clean))
    assert result.format == "JPEG" and not dict(result.getexif())
    assert set(result.info) <= {"jfif", "jfif_version", "jfif_unit", "jfif_density"}
    assert b"Secret" not in clean and b"Exif" not in clean


def test_rotation_is_kept():
    assert Image.open(io.BytesIO(sanitize_image(photo(orientation=6)))).size == (200, 300)


def test_large_photo_fits_provider_limit():
    noise = Image.effect_noise((4000, 3000), 90).convert("RGB")
    out = io.BytesIO()
    noise.save(out, "JPEG", quality=60)
    clean = sanitize_image(out.getvalue())
    assert len(clean) <= MAX_OUTPUT_BYTES and max(Image.open(io.BytesIO(clean)).size) <= 2048


def test_bad_images_are_refused():
    good = photo("PNG")
    for bad in (good[: len(good) // 2], b"\x89PNG\r\n\x1a\n" + b"0" * 100, photo(size=(10, 10))):
        with pytest.raises(UnsafeImageError):
            sanitize_image(bad)
    bomb = io.BytesIO()
    Image.new("1", (12000, 12000)).save(bomb, "PNG")
    with pytest.raises(UnsafeImageError):
        sanitize_image(bomb.getvalue())


RESULT = dict(
    summary="s", observations=["o"], uncertainty="u", limitations=[], recommended_next_steps=[],
    emergency_warning_signs=[], emergency_warning=None, disclaimer="d", model="test-model",
)


@pytest.fixture
def sent(monkeypatch):
    calls = []

    async def fake(image_bytes, content_type, symptoms="", language="en"):
        calls.append((image_bytes, content_type))
        return {k: list(v) if isinstance(v, list) else v for k, v in RESULT.items()}

    monkeypatch.setattr(main, "analyze_medical_image", fake)
    return calls


ROUTES = [("/api/image-analysis", "symptoms"), ("/api/chat/image", "message")]


def send(client, url, data=None, file=None, kind="image/jpeg"):
    return client.post(url, data=data or {}, files={"file": ("x.jpg", file or photo(), kind)})


@pytest.mark.parametrize("url,field", ROUTES)
def test_consent_is_required_and_recorded(patient, sent, url, field):
    assert send(patient, url).status_code == 400
    assert send(patient, url, dict(consent="false")).status_code == 400
    assert sent == []
    assert send(patient, url, dict(consent="true")).status_code == 200
    image, kind = sent[0]
    assert kind == "image/jpeg" and b"Secret" not in image and b"Exif" not in image

    import psycopg
    from conftest import TEST_URL

    with psycopg.connect(TEST_URL) as conn:
        assert conn.execute("SELECT ai_image_consent_at FROM users").fetchone()[0] is not None


@pytest.mark.parametrize("url,field", ROUTES)
def test_uploads_are_checked(patient, sent, url, field):
    ok = dict(consent="true")
    assert send(patient, url, ok, b"MZ fake").status_code == 400
    assert send(patient, url, ok, b"<svg/>", "image/svg+xml").status_code == 400
    assert send(patient, url, ok, b"\xff\xd8\xff" + b"0" * 6_000_000).status_code == 400
    assert send(patient, url, {**ok, field: "x" * 2001}).status_code == 422
    assert sent == []


@pytest.mark.parametrize("url,field", ROUTES)
def test_photo_daily_limit(patient, sent, url, field):
    settings.AI_IMAGE_DAILY_PER_USER = 1
    assert [send(patient, url, dict(consent="true")).status_code for _ in range(2)] == [200, 429]


def test_urgent_note_gets_guidance_even_when_photo_fails(patient):
    note = "severe chest pain"
    chat = send(patient, "/api/chat/image", dict(consent="true", message=note))
    assert chat.status_code == 200 and chat.json()["emergency_notice"] and "999" in chat.text
    no_consent = send(patient, "/api/chat/image", dict(message=note))
    assert no_consent.status_code == 200 and "999" in no_consent.text
    page = send(patient, "/api/image-analysis", dict(consent="true", symptoms=note))
    assert page.status_code == 503 and "999" in page.json()["detail"]


def test_urgent_note_is_shown_with_results(patient, sent):
    page = send(patient, "/api/image-analysis", dict(consent="true", symptoms="can't breathe"))
    assert "999" in page.json()["emergency_warning_signs"][0]
