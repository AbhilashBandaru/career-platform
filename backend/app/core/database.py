from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping replaces dead connections, e.g. after the database restarts.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


class Base(DeclarativeBase):
    pass


def get_session() -> Iterator[Session]:
    """One database session per request."""
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


def check_database() -> tuple[bool, str]:
    """Return (ok, message). Error details are not exposed: they can contain secrets."""
    try:
        with get_engine().connect() as connection:
            installed = connection.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
    except Exception:
        return False, "Cannot connect. Is Docker Desktop running?"
    if not installed:
        return False, "Connected, but migrations have not run. Run setup.ps1."
    return True, "Connected, vector search enabled"
