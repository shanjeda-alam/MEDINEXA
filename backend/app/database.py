import functools
import inspect

from fastapi.routing import APIRoute
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    # Supabase's Session pooler allows 15 connections on small plans. Leave some for backups and tools.
    pool_size=5,
    max_overflow=5,
)

# Loaded objects stay readable after a commit, so a request can give its connection back early.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)


class Base(DeclarativeBase):
    pass


def release(db) -> None:
    """Give the connection back between the steps of a request.

    A request that kept one while waiting (for the AI, a photo, or a free thread) could
    block every other request. Call this only when nothing unsaved is pending.
    """
    db.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _releasing(endpoint):
    if inspect.iscoroutinefunction(endpoint) or hasattr(endpoint, "releases_connection"):
        return endpoint

    @functools.wraps(endpoint)
    def run(*args, **kwargs):
        answer = endpoint(*args, **kwargs)
        db = kwargs.get("db")
        if db is not None:
            if db.new or db.dirty or db.deleted:  # the route chose not to save these
                db.rollback()
            else:
                release(db)
        return answer

    run.releases_connection = True
    return run


class ReleasingRoute(APIRoute):
    """Returns the connection as soon as the route function ends.

    FastAPI then needs another free thread to build the answer. If all threads were waiting
    for a connection held by such requests, the whole site would stand still.
    """

    def __init__(self, path, endpoint, **kwargs):
        super().__init__(path, _releasing(endpoint), **kwargs)
