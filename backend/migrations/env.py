from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings

url = context.config.attributes.get("database_url") or get_settings().database_url

with create_engine(url).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
