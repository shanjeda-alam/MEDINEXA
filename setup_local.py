"""Makes the settings files for running Medinexa AI on this PC. Needs only Python 3.

  python setup_local.py

Asks for the AI provider and its key (the key is not shown while you type). Makes fresh random secrets for this
PC only. Never changes a file that already exists. The files are ignored by Git and must never be shared.
"""

import base64
import getpass
import os
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fill(example: Path, values: dict[str, str]) -> str:
    text = example.read_text(encoding="utf-8")
    for name, value in values.items():
        line = re.compile(rf"^{name}=.*$", re.M)
        text = line.sub(lambda _: f"{name}={value}", text, count=1) if line.search(text) else f"{text.rstrip()}\n{name}={value}\n"
    return text


def write(path: Path, text: str) -> None:
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
    print(f"  made {path.relative_to(HERE)}")


def ask_ai() -> dict[str, str]:
    print("Which AI provider?\n  1  Groq\n  2  Another one with an OpenAI-compatible address\n  3  None yet\n  4  Google Gemini")
    choice = input("1, 2, 3 or 4: ").strip()
    if choice == "1":
        return {"AI_PROVIDER": "groq", "GROQ_API_KEY": getpass.getpass("Groq key (hidden): ").strip()}
    if choice == "4":
        return {"AI_PROVIDER": "google_gemini", "GOOGLE_GEMINI_API_KEY": getpass.getpass("Google key (hidden): ").strip()}
    if choice != "2":
        return {}
    address = input("Address, for example https://api.example.com : ").strip()
    if not address.startswith("https://"):
        sys.exit("The address must start with https://. Nothing was made.")
    name = input("Name that patients will read as the receiver of their messages: ").strip()
    if not name:
        sys.exit("A name is needed, because patients must know who gets their data. Nothing was made.")
    return {
        "AI_PROVIDER": "openai_compatible", "AI_BASE_URL": address, "AI_PROVIDER_NAME": name,
        "AI_API_FORMAT": "chat" if input("Format, responses or chat [responses]: ").strip().lower() == "chat" else "responses",
        "AI_API_KEY": getpass.getpass("Key (hidden): ").strip(),
        "AI_MODEL": input("Exact model name (empty if not known yet): ").strip(),
        "AI_VISION_MODEL": input("Model name for photos (empty to keep photos off): ").strip(),
    }


def main() -> None:
    files = {"root": HERE / ".env", "backend": HERE / "backend" / ".env", "frontend": HERE / "frontend" / ".env.local"}
    there = [str(p.relative_to(HERE)) for p in files.values() if p.exists()]
    if there:
        sys.exit(f"Already there: {', '.join(there)}. Nothing was changed. Rename them first if you want new ones.")
    ai = ask_ai()
    if any(re.search(r"[\s#'\"$\\]", v) for k, v in ai.items() if k != "AI_PROVIDER_NAME") or re.search(r"[#'\"$\\]", ai.get("AI_PROVIDER_NAME", "")):
        sys.exit("A value holds a space, quote, $ or #. Please check what you typed. Nothing was made.")
    if "AI_PROVIDER_NAME" in ai:
        ai["AI_PROVIDER_NAME"] = f'"{ai["AI_PROVIDER_NAME"]}"'
    key = lambda: base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()  # noqa: E731
    password = secrets.token_hex(16)
    common = ai | {"JWT_SECRET": secrets.token_urlsafe(48), "DOCUMENT_ENCRYPTION_KEY": key(), "RECORDS_ENCRYPTION_KEY": key(), "PAYMENT_MODE": "demo"}
    write(files["root"], fill(HERE / ".env.example", common | {
        "DATABASE_URL": f"postgresql://postgres:{password}@db:5432/postgres", "DEMO_DB_PASSWORD": password,
        # So that a plain "docker compose" uses the demo database too.
        "COMPOSE_FILE": f"docker-compose.yml{os.pathsep}docker-compose.demo.yml"}))
    write(files["backend"], fill(HERE / "backend" / ".env.example", common | {
        "DATABASE_URL": f"postgresql://postgres:{password}@127.0.0.1:5433/postgres"}))
    write(files["frontend"], fill(HERE / "frontend" / ".env.example", {}))
    print("\nStill empty on purpose: email (SMTP_), real payments (SSLCOMMERZ_). The site runs without them.")
    print("Next: docker compose up --build -d")
    print("Then: docker compose exec backend python check_ai.py --all")


if __name__ == "__main__":
    main()
