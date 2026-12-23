"""Uses the real PostgreSQL. A temporary database is created and removed."""
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text

from app.core import database
from app.core.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def temp_database_url():
    base = make_url(get_settings().database_url)
    name = f"test_{uuid.uuid4().hex[:12]}"
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield base.set(database=name).render_as_string(hide_password=False)
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


def test_migration_and_vector_search(temp_database_url, monkeypatch):
    engine = create_engine(temp_database_url)
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = temp_database_url

    assert database.check_database()[0] is False  # not migrated yet
    command.upgrade(config, "head")
    assert database.check_database()[0] is True
    with engine.connect() as connection:
        distance = connection.execute(text("SELECT '[1,0]'::vector <=> '[0,1]'::vector")).scalar()
    assert distance == pytest.approx(1.0)
    command.downgrade(config, "base")
    assert database.check_database()[0] is False
    engine.dispose()


def test_unreachable_database(monkeypatch):
    engine = create_engine("postgresql+psycopg://x:y@127.0.0.1:1/none",
                           connect_args={"connect_timeout": 2})
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    ok, message = database.check_database()
    assert ok is False and "Cannot connect" in message
