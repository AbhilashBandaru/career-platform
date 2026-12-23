"""Uploaded files, their extracted text and the background task queue."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"


def _time(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def _file_id(**kwargs) -> sa.Column:
    return sa.Column("file_id", sa.Uuid, sa.ForeignKey("files.id", ondelete="CASCADE"),
                     nullable=False, **kwargs)


def upgrade() -> None:
    op.create_table(
        "files",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        _time("created_at"),
        sa.UniqueConstraint("user_id", "sha256", name="uq_files_owner_content"),
    )
    op.create_table(
        "file_texts",
        _file_id(primary_key=True),
        sa.Column("pages", JSONB, nullable=False),
        sa.Column("char_count", sa.Integer, nullable=False),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid, primary_key=True),
        _file_id(index=True, unique=True),
        sa.Column("status", sa.String(10), nullable=False, index=True),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error", sa.String(300)),
        _time("created_at"), _time("updated_at"),
    )


def downgrade() -> None:
    op.drop_table("tasks")
    op.drop_table("file_texts")
    op.drop_table("files")
