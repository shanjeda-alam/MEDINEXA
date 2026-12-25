"""Check production settings before starting. Prints results only, never secret values.

    python preflight.py            configuration, database and provider checks
    python preflight.py --offline  configuration only

The Groq check lists models and uses no paid tokens. Nothing is written anywhere.
"""

import sys

failures = 0


def report(ok: bool | None, name: str, detail: str = "") -> None:
    global failures
    label = "PASS" if ok else ("WARN" if ok is None else "FAIL")
    failures += ok is False
    print(f"[{label}] {name}{': ' + detail if detail else ''}")


def main() -> int:
    try:
        from app.config import settings
    except RuntimeError as exc:
        report(False, "Settings", str(exc))
        return 1

    report(settings.is_production, "APP_ENV", settings.APP_ENV)
    report(settings.FRONTEND_ORIGIN.startswith("https://"), "FRONTEND_ORIGIN", settings.FRONTEND_ORIGIN)
    report(settings.COOKIE_SECURE, "COOKIE_SECURE")
    report(True, "JWT_SECRET", f"set, {len(settings.JWT_SECRET)} characters")
    report(True if settings.TRUSTED_PROXY_HOPS else None, "TRUSTED_PROXY_HOPS",
           f"{settings.TRUSTED_PROXY_HOPS} (use 1 behind Caddy; 0 makes all visitors share one login limit)")
    report(bool(settings.ai_key), {"groq": "GROQ_API_KEY", "google_gemini": "GOOGLE_GEMINI_API_KEY"}.get(settings.AI_PROVIDER, "AI_API_KEY"))
    report(bool(settings.ai_model), "AI model", settings.ai_model or "not set. Run check_ai.py to see the names")
    report(bool(settings.ai_vision_model), "AI model for photos", settings.ai_vision_model or "not set: photos stay off")
    report(True if not settings.SHOW_DOCTOR_CONTACT else None, "SHOW_DOCTOR_CONTACT", str(settings.SHOW_DOCTOR_CONTACT))
    report(True if settings.email_enabled else None, "Email (SMTP)",
           f"{settings.SMTP_HOST}:{settings.SMTP_PORT}, {settings.SMTP_SECURITY}" if settings.email_enabled
           else "not set: password reset and email verification stay off")

    report(True if settings.doctor_registration_enabled else None, "DOCUMENT_ENCRYPTION_KEY",
           "set: doctors can apply" if settings.doctor_registration_enabled else "not set: doctor registration stays closed")

    report(True if settings.records_enabled else None, "RECORDS_ENCRYPTION_KEY",
           "set: an admin can open medical records" if settings.records_enabled else "not set: medical records stay closed")
    report({"off": None, "demo": None}.get(settings.PAYMENT_MODE, True), "PAYMENT_MODE", {
        "off": "off: no online payment", "demo": "demo: simulated payments, no real money",
        "sandbox": "sandbox: the gateway's test system", "live": "LIVE: real money"}[settings.PAYMENT_MODE])
    if settings.CLAMAV_HOST:
        from app.record_store import ScannerError, scan
        try:
            report(scan(b"test"), "Virus scanner", "answers")
        except ScannerError:
            report(False, "Virus scanner", "does not answer: uploads would be refused")

    try:
        from sqlalchemy.engine import make_url
        url = make_url(settings.database_url)
        report(True, "DATABASE_URL", f"port {url.port}, {'pooler' if 'pooler' in url.host else 'direct'} connection")
        if url.port == 6543:
            report(False, "Database mode", "use the Session pooler (port 5432), not the Transaction pooler")
        elif url.host.startswith("db.") and url.host.endswith(".supabase.co"):
            report(None, "Database mode", "direct connections need IPv6; if this fails use the Session pooler string")
    except RuntimeError as exc:
        report(False, "DATABASE_URL", str(exc))
        return 1

    if "--offline" in sys.argv:
        return int(bool(failures))

    import httpx
    from sqlalchemy import text
    from app.database import engine
    from app.main import ALL_TABLES, _check_database_ready

    try:
        with engine.connect() as connection:
            role = connection.execute(text("SELECT current_user")).scalar()
            rows = connection.execute(text(
                "SELECT c.relname, pg_get_userbyid(c.relowner), c.relrowsecurity FROM pg_class c "
                "WHERE c.relnamespace = 'public'::regnamespace AND c.relname = ANY(:n)"
            ), {"n": list(ALL_TABLES)}).all()
            encrypted = connection.execute(text(
                "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"
            )).scalar()
            bypass = connection.execute(text(
                "SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname = current_user"
            )).scalar()
        report(True, "Database connection", f"role {role}")
        # Through a pooler this row describes the pooler-to-database leg.
        report(True if encrypted else None, "Database encryption", "on" if encrypted else "not confirmed; keep sslmode=require")
        report(len(rows) == len(ALL_TABLES), "Tables", f"{len(rows)} of {len(ALL_TABLES)} found")
        report(all(r[2] for r in rows), "Row-level security", "on for every table" if all(r[2] for r in rows) else "OFF on some tables")
        report(bool(bypass) or all(r[1] == role for r in rows), "API can read its tables")
        _check_database_ready()
        report(True, "Database migrations")
    except Exception as exc:
        # The message can contain the host, so only the type and our own text are shown.
        report(False, "Database", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__)

    def fetch(name: str, url: str, headers: dict[str, str]):
        try:
            response = httpx.get(url, headers=headers, timeout=15)
            report(response.status_code == 200, name, f"HTTP {response.status_code}")
            return response.json() if response.status_code == 200 else {}
        except (httpx.HTTPError, ValueError) as exc:
            report(False, name, type(exc).__name__)
            return {}

    if settings.email_enabled:
        from app.mailer import connect
        import smtplib
        try:
            with connect() as server:
                server.noop()
            report(True, "SMTP sign-in", "no message was sent")
        except (OSError, smtplib.SMTPException) as exc:
            report(False, "SMTP sign-in", type(exc).__name__)

    google = settings.AI_PROVIDER == "google_gemini"
    base = {"groq": "https://api.groq.com/openai/v1", "google_gemini": settings.GOOGLE_GEMINI_BASE_URL}.get(settings.AI_PROVIDER, settings.AI_BASE_URL)
    models = fetch(f"AI provider: {settings.ai_provider_name}", f"{base}/models{'?pageSize=1000' if google else ''}",
                   {"x-goog-api-key": settings.ai_key} if google else {"Authorization": f"Bearer {settings.ai_key}", "User-Agent": "MedinexaAI/1.0"})
    if models:
        available = {str(m.get("name")).removeprefix("models/") for m in models.get("models", [])} if google else {m.get("id") for m in models.get("data", [])}
        for name in dict.fromkeys((settings.ai_model, settings.ai_vision_model)):
            report(name in available, f"AI model {name or '(not set)'}")

    print("\nREADY" if not failures else f"\nNOT READY: {failures} problem(s) to fix")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
