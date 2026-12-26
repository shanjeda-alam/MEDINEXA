import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")


class Settings:
    def __init__(self) -> None:
        self.DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

        self.SUPABASE_URL = (
            os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL") or ""
        ).strip().rstrip("/")
        self.SUPABASE_ANON_KEY = (
            os.getenv("SUPABASE_ANON_KEY")
            or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY")
            or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")
            or ""
        ).strip()
        self.SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        self.SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "").strip()

        self.JWT_SECRET = os.getenv("JWT_SECRET", "dev-insecure-change-me-in-env")
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "10080"))
        self.COOKIE_NAME = "medinexa_session"
        self.COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

        self.FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
        self.GROQ_MODEL = (
            os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
            or "openai/gpt-oss-20b"
        )
        self.GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "").strip()
        self.INDUSTRIAL_DEFECT_CHECKPOINT = os.getenv(
            "INDUSTRIAL_DEFECT_CHECKPOINT", ""
        ).strip()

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

        raw_url = self.DATABASE_URL.strip().strip('"').strip("'")
        if raw_url.startswith("DATABASE_URL="):
            raw_url = raw_url[len("DATABASE_URL=") :].strip().strip('"').strip("'")
        if "://" in raw_url:
            scheme, rest = raw_url.split("://", 1)
            if scheme.lower().startswith("postgres"):
                raw_url = f"postgresql+psycopg://{rest}"

        try:
            url = make_url(raw_url)
        except ArgumentError as exc:
            raise RuntimeError(
                "DATABASE_URL must be a valid Supabase PostgreSQL connection URL."
            ) from exc

        if not url.drivername.startswith("postgresql"):
            raise RuntimeError(
                f"DATABASE_URL must use PostgreSQL with the psycopg v3 driver (got scheme '{url.drivername}')."
            )
        if not url.host or not url.database:
            raise RuntimeError(
                "DATABASE_URL must include the PostgreSQL host and database name."
            )

        return url.set(drivername="postgresql+psycopg").render_as_string(
            hide_password=False
        )


settings = Settings()
