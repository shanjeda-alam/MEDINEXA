from sqlalchemy.engine import make_url

from app.config import Settings


def test_supabase_postgres_url_uses_psycopg_driver(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://dbuser:secret@db.example.test:5432/postgres?sslmode=require",
    )

    url = make_url(Settings().database_url)

    assert url.drivername == "postgresql+psycopg"
    assert url.password == "secret"
    assert url.query["sslmode"] == "require"
