import base64
import binascii
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

MIN_JWT_SECRET_LENGTH = 32


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _env_int(name: str, default: int, minimum: int = 0) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a whole number.") from exc


class Settings:
    def __init__(self) -> None:
        self.APP_ENV = os.getenv("APP_ENV", "development").strip().lower() or "development"
        self.DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

        self.JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRE_MINUTES = _env_int("JWT_EXPIRE_MINUTES", 10080, minimum=5)
        self.COOKIE_NAME = "medinexa_session"
        self.COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)

        self.FRONTEND_ORIGIN = os.getenv(
            "FRONTEND_ORIGIN", "http://localhost:3000"
        ).strip().rstrip("/")

        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
        self.GROQ_MODEL = (
            os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
            or "openai/gpt-oss-20b"
        )
        self.GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "").strip()
        # groq, google_gemini with the GOOGLE_GEMINI_ values, or openai_compatible with the AI_ values.
        self.AI_PROVIDER = os.getenv("AI_PROVIDER", "groq").strip().lower() or "groq"
        base = os.getenv("AI_BASE_URL", "").strip().rstrip("/")
        self.AI_BASE_URL = f"{base}/v1" if base and not urlsplit(base).path else base
        self.AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
        self.AI_MODEL = os.getenv("AI_MODEL", "").strip()
        # Empty keeps photo features off: not every model can see.
        self.AI_VISION_MODEL = os.getenv("AI_VISION_MODEL", "").strip()
        self.AI_API_FORMAT = os.getenv("AI_API_FORMAT", "responses").strip().lower() or "responses"
        # Patients read this name when they are asked for consent, so it must be the real receiver.
        self.AI_PROVIDER_NAME = os.getenv("AI_PROVIDER_NAME", "").strip()
        self.GOOGLE_GEMINI_API_KEY = os.getenv("GOOGLE_GEMINI_API_KEY", "").strip()
        self.GOOGLE_GEMINI_MODEL = os.getenv("GOOGLE_GEMINI_MODEL", "").strip() or "gemini-4-hydrogen"
        self.GOOGLE_GEMINI_BASE_URL = (
            os.getenv("GOOGLE_GEMINI_BASE_URL", "").strip() or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.INDUSTRIAL_DEFECT_CHECKPOINT = os.getenv(
            "INDUSTRIAL_DEFECT_CHECKPOINT", ""
        ).strip()

        # Doctor phone numbers and schedules stay hidden until data-usage permission
        # and accuracy are confirmed.
        self.SHOW_DOCTOR_CONTACT = _env_bool("SHOW_DOCTOR_CONTACT", False)
        # Email links (verification and password reset). Off until SMTP_HOST is set.
        self.SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
        self.SMTP_PORT = _env_int("SMTP_PORT", 587, minimum=1)
        self.SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
        self.SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
        self.SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
        # starttls (port 587), ssl (port 465) or none (local testing only)
        self.SMTP_SECURITY = os.getenv("SMTP_SECURITY", "starttls").strip().lower() or "starttls"

        # Encrypts doctors' verification documents. Doctor registration stays closed until it is set.
        self.DOCUMENT_ENCRYPTION_KEY = os.getenv("DOCUMENT_ENCRYPTION_KEY", "").strip()

        # Encrypts medical records, lab readings and prescriptions. They stay closed until it is set.
        self.RECORDS_ENCRYPTION_KEY = os.getenv("RECORDS_ENCRYPTION_KEY", "").strip()
        # All records together. A full database would stop the whole site, so new files are refused first.
        self.RECORDS_TOTAL_MB = _env_int("RECORDS_TOTAL_MB", 250, minimum=1)
        # Optional ClamAV scanner for uploaded records. When it is set, every file must pass it.
        self.CLAMAV_HOST = os.getenv("CLAMAV_HOST", "").strip()
        self.CLAMAV_PORT = _env_int("CLAMAV_PORT", 3310, minimum=1)

        # Paying for appointments: off, demo (simulated, no gateway), sandbox (SSLCOMMERZ test system) or live.
        self.PAYMENT_MODE = os.getenv("PAYMENT_MODE", "off").strip().lower() or "off"
        self.SSLCOMMERZ_STORE_ID = os.getenv("SSLCOMMERZ_STORE_ID", "").strip()
        self.SSLCOMMERZ_STORE_PASSWORD = os.getenv("SSLCOMMERZ_STORE_PASSWORD", "").strip()
        # The public address of this API. The gateway sends its answers there.
        self.PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "").strip().rstrip("/")

        # Number of trusted reverse proxies in front of the API (Caddy = 1).
        self.TRUSTED_PROXY_HOPS = _env_int("TRUSTED_PROXY_HOPS", 0)
        self.AI_CHAT_DAILY_PER_USER = _env_int("AI_CHAT_DAILY_PER_USER", 60)
        self.AI_IMAGE_DAILY_PER_USER = _env_int("AI_IMAGE_DAILY_PER_USER", 10)
        self.AI_CHAT_DAILY_TOTAL = _env_int("AI_CHAT_DAILY_TOTAL", 900)
        self.AI_IMAGE_DAILY_TOTAL = _env_int("AI_IMAGE_DAILY_TOTAL", 100)

        self._validate()

    @property
    def _own_ai(self) -> bool:
        return self.AI_PROVIDER == "openai_compatible"

    @property
    def _gemini(self) -> bool:
        return self.AI_PROVIDER == "google_gemini"

    @property
    def ai_key(self) -> str:
        return self.GOOGLE_GEMINI_API_KEY if self._gemini else self.AI_API_KEY if self._own_ai else self.GROQ_API_KEY

    @property
    def ai_model(self) -> str:
        return self.GOOGLE_GEMINI_MODEL if self._gemini else self.AI_MODEL if self._own_ai else self.GROQ_MODEL

    @property
    def ai_vision_model(self) -> str:
        return self.GOOGLE_GEMINI_MODEL if self._gemini else self.AI_VISION_MODEL if self._own_ai else self.GROQ_VISION_MODEL

    @property
    def ai_provider_name(self) -> str:
        return "Google Gemini" if self._gemini else self.AI_PROVIDER_NAME if self._own_ai else "Groq"

    def _key(self, name: str) -> bytes:
        try:
            key = base64.urlsafe_b64decode(getattr(self, name))
        except (binascii.Error, ValueError):
            key = b""
        if len(key) != 32:
            raise RuntimeError(f"{name} must be 32 bytes in base64. See DEPLOYMENT_GUIDE.md.")
        return key

    @property
    def document_key(self) -> bytes:
        return self._key("DOCUMENT_ENCRYPTION_KEY")

    @property
    def records_key(self) -> bytes:
        return self._key("RECORDS_ENCRYPTION_KEY")

    @property
    def records_enabled(self) -> bool:
        return bool(self.RECORDS_ENCRYPTION_KEY)

    @property
    def doctor_registration_enabled(self) -> bool:
        return bool(self.DOCUMENT_ENCRYPTION_KEY)

    @property
    def email_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_FROM)

    @property
    def payment_gateway(self) -> bool:
        return self.PAYMENT_MODE in ("sandbox", "live")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    def _validate(self) -> None:
        """Refuse to start with settings that would be unsafe."""
        if self.APP_ENV not in ("development", "production"):
            raise RuntimeError("APP_ENV must be 'development' or 'production'.")
        if len(self.JWT_SECRET) < MIN_JWT_SECRET_LENGTH:
            raise RuntimeError(
                f"JWT_SECRET is required and must be at least {MIN_JWT_SECRET_LENGTH} "
                "characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        if self.DOCUMENT_ENCRYPTION_KEY:
            self.document_key  # stops here if the key is not usable
        if self.RECORDS_ENCRYPTION_KEY:
            if self.records_key == (self.document_key if self.DOCUMENT_ENCRYPTION_KEY else None):
                raise RuntimeError("RECORDS_ENCRYPTION_KEY must be a different key from DOCUMENT_ENCRYPTION_KEY.")
        if self.AI_PROVIDER not in ("groq", "google_gemini", "openai_compatible"):
            raise RuntimeError("AI_PROVIDER must be groq, google_gemini or openai_compatible.")
        if self._own_ai or self._gemini:
            name = "GOOGLE_GEMINI_BASE_URL" if self._gemini else "AI_BASE_URL"
            address = urlsplit(getattr(self, name))
            local = not self.is_production and address.scheme == "http" and address.hostname in ("localhost", "127.0.0.1")
            if not address.hostname or not (address.scheme == "https" or local) or address.query or "@" in address.netloc:
                raise RuntimeError(f"{name} must be the https:// address of the AI provider.")
        if self._own_ai:
            if self.AI_API_FORMAT not in ("responses", "chat"):
                raise RuntimeError("AI_API_FORMAT must be responses or chat.")
            if not self.AI_PROVIDER_NAME:
                raise RuntimeError("Set AI_PROVIDER_NAME. Patients must be told who receives their messages and photos.")
        if self.PAYMENT_MODE not in ("off", "demo", "sandbox", "live"):
            raise RuntimeError("PAYMENT_MODE must be off, demo, sandbox or live.")
        if self.payment_gateway:
            if not (self.SSLCOMMERZ_STORE_ID and self.SSLCOMMERZ_STORE_PASSWORD):
                raise RuntimeError(
                    "PAYMENT_MODE needs SSLCOMMERZ_STORE_ID and SSLCOMMERZ_STORE_PASSWORD. See DEPLOYMENT_GUIDE.md.")
            if urlsplit(self.PUBLIC_API_URL).scheme != "https":
                raise RuntimeError("PAYMENT_MODE needs PUBLIC_API_URL, the https:// address of this API.")
        if self.PAYMENT_MODE == "live" and not self.is_production:
            raise RuntimeError("PAYMENT_MODE=live is only allowed with APP_ENV=production.")
        if self.SMTP_SECURITY not in ("starttls", "ssl", "none"):
            raise RuntimeError("SMTP_SECURITY must be starttls, ssl or none.")
        if not self.is_production:
            return
        problems = []
        if self.SMTP_HOST and not self.SMTP_FROM:
            problems.append("SMTP_FROM is required when SMTP_HOST is set")
        if self.SMTP_HOST and self.SMTP_SECURITY == "none":
            problems.append("SMTP_SECURITY must be starttls or ssl")
        origin = urlsplit(self.FRONTEND_ORIGIN)
        if origin.scheme != "https" or not origin.hostname or origin.path:
            problems.append("FRONTEND_ORIGIN must be an https:// address with no path")
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE must be true")
        if problems:
            raise RuntimeError("Unsafe production settings: " + "; ".join(problems) + ".")

    @property
    def is_postgres(self) -> bool:
        return True

    @property
    def database_url(self) -> str:
        if not self.DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL is required. Set it in backend/.env to your Supabase "
                "PostgreSQL connection string."
            )

        raw_url = self.DATABASE_URL
        if raw_url.startswith("postgres://"):
            raw_url = "postgresql+psycopg://" + raw_url[len("postgres://") :]
        elif raw_url.startswith("postgresql://"):
            raw_url = "postgresql+psycopg://" + raw_url[len("postgresql://") :]

        try:
            url = make_url(raw_url)
        except ArgumentError as exc:
            raise RuntimeError(
                "DATABASE_URL must be a valid Supabase PostgreSQL connection URL."
            ) from exc

        if url.drivername not in ("postgresql+psycopg", "postgresql"):
            raise RuntimeError(
                "DATABASE_URL must use PostgreSQL with the psycopg v3 driver."
            )
        if not url.host or not url.database:
            raise RuntimeError(
                "DATABASE_URL must include the PostgreSQL host and database name."
            )

        return url.set(drivername="postgresql+psycopg").render_as_string(
            hide_password=False
        )


settings = Settings()
