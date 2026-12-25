"""Opens PDFs that strangers sent. Runs as its own short-lived process, never inside the API.

It has no settings, passwords or network use, little memory and little time. If a file breaks it, only it stops.

    python -m app.pdf_worker check      JSON: pages, text of each page
    python -m app.pdf_worker page 1     JPEG of page 1
"""

import io
import json
import sys

MAX_PAGES = 30
MAX_TEXT = 60_000
MAX_SIDE = 1800
# A medical document needs none of these. They can start programs, send data or carry other files.
FORBIDDEN = {
    "/JavaScript", "/JS", "/Launch", "/EmbeddedFile", "/EmbeddedFiles", "/RichMedia", "/XFA", "/SubmitForm",
    "/ImportData", "/Rendition", "/GoToR", "/GoToE", "/Movie", "/Sound", "/FileAttachment",
}


def limit() -> None:
    try:
        import resource
    except ImportError:  # Windows, for development only
        return
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))  # cannot write files
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def fail(reason: str):
    json.dump({"error": reason}, sys.stdout)
    sys.stdout.flush()
    sys.exit(0)


def active_content(data: bytes) -> bool:
    """Looks at every object, also inside compressed streams, where a simple text search is blind."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject

    reader = PdfReader(io.BytesIO(data), strict=False)
    numbers = {(n, g) for g, rows in reader.xref.items() for n in rows} | {(n, 0) for n in reader.xref_objStm}
    waiting = [reader.trailer]
    for n, g in numbers:
        waiting.append(reader.get_object(IndirectObject(n, g, reader)))
    while waiting:
        item = waiting.pop()
        if isinstance(item, DictionaryObject):
            for key, value in item.items():
                if key in FORBIDDEN:
                    return True
                waiting.append(value)
        elif isinstance(item, ArrayObject):
            waiting.extend(item)
        elif isinstance(item, NameObject) and item in FORBIDDEN:
            return True
    return False


def main(argv: list[str]) -> None:
    limit()
    data = sys.stdin.buffer.read()
    import pypdfium2 as pdfium

    try:
        document = pdfium.PdfDocument(data)
        count = len(document)
    except pdfium.PdfiumError as exc:
        fail("locked" if "password" in str(exc).lower() else "broken")
    if not 1 <= count:
        fail("broken")
    if count > MAX_PAGES:
        fail("long")

    if argv[0] == "check":
        try:
            if active_content(data):
                fail("active")
        except SystemExit:
            raise
        except Exception:  # what cannot be inspected is not accepted
            fail("broken")
        texts, left = [], MAX_TEXT
        for number in range(count):
            page = document[number]
            width, height = page.get_size()
            if not (1 < width < 20_000 and 1 < height < 20_000):
                fail("broken")
            words = page.get_textpage().get_text_bounded()[:left]
            left -= len(words)
            texts.append(words)
        json.dump({"pages": count, "text": texts}, sys.stdout)
    else:
        number = int(argv[1])
        if not 1 <= number <= count:
            fail("page")
        page = document[number - 1]
        scale = min(MAX_SIDE / max(page.get_size()), 3)
        picture = page.render(scale=scale, may_draw_forms=False).to_pil().convert("RGB")
        picture.save(sys.stdout.buffer, format="JPEG", quality=85)
    sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv[1:])
