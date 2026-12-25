"""Uses the real PostgreSQL. A temporary database is created and removed."""
import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.core import database
from conftest import alembic_config


def test_migration_and_vector_search(temp_database_url, monkeypatch):
    engine = create_engine(temp_database_url)
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    config = alembic_config(temp_database_url)

    assert database.check_database()[0] is False  # not migrated yet
    command.upgrade(config, "head")
    assert database.check_database()[0] is True
    assert {"users", "sessions", "audit_events", "files", "file_texts", "tasks", "resumes", "resume_versions", "jobs", "job_matches", "collections", "documents", "chunks", "messages", "interview_sessions", "interview_questions", "goals", "roadmap_items"} <= set(inspect(engine).get_table_names())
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
