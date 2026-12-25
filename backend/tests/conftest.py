"""Database tests use the real PostgreSQL, in temporary databases."""
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text

from app.auth.security import password_attempts
from app.core import database
from app.core.config import get_settings
from app.core.security import api_requests, registrations
from app.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config(url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = url
    return config


@contextmanager
def temporary_database():
    base = make_url(get_settings().database_url)
    name = f"test_{uuid.uuid4().hex[:12]}"
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    try:
        yield base.set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


@pytest.fixture
def temp_database_url():
    with temporary_database() as url:
        yield url


@pytest.fixture(scope="session")
def migrated_engine():
    with temporary_database() as url:
        command.upgrade(alembic_config(url), "head")
        engine = create_engine(url)
        yield engine
        engine.dispose()


@pytest.fixture
def db_engine(migrated_engine, monkeypatch, tmp_path):
    """An empty, migrated database that the app uses for this test."""
    with migrated_engine.begin() as connection:
        connection.execute(text("TRUNCATE users CASCADE"))
    monkeypatch.setattr(database, "get_engine", lambda: migrated_engine)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "uploads")
    password_attempts.clear()
    api_requests.clear()
    registrations.clear()
    return migrated_engine


@pytest.fixture
def client():
    return TestClient(create_app())


@pytest.fixture
def make_client(db_engine):
    """Each client is a separate browser with its own cookies."""
    return lambda: TestClient(create_app())
