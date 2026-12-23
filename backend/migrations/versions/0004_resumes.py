"""Resumes, versions, findings; the task queue learns new task types."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ref(name: str, table: str, **kwargs) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
                     nullable=False, **kwargs)


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "resumes", _id(), _ref("user_id", "users", index=True), _ref("file_id", "files", unique=True),
        sa.Column("title", sa.String(255), nullable=False), _created(),
    )
    op.create_table(
        "resume_versions", _id(), _ref("resume_id", "resumes", index=True),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("data", JSONB), sa.Column("analysis", JSONB), sa.Column("model", sa.String(100)),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)), _created(),
        sa.UniqueConstraint("resume_id", "number", name="uq_version_number"),
    )
    op.create_table(
        "resume_findings", _id(), _ref("version_id", "resume_versions", index=True),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("rule", sa.String(50), nullable=False),
        sa.Column("message", sa.Text, nullable=False), sa.Column("evidence", sa.Text, nullable=False),
        sa.Column("suggestion", sa.Text), sa.Column("decision", sa.String(10), nullable=False),
    )
    op.add_column("tasks", sa.Column("type", sa.String(20), nullable=False, server_default="parse"))
    op.add_column("tasks", sa.Column("version_id", sa.Uuid,
                                     sa.ForeignKey("resume_versions.id", ondelete="CASCADE"), index=True))
    op.alter_column("tasks", "file_id", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM tasks WHERE file_id IS NULL")
    op.alter_column("tasks", "file_id", nullable=False)
    op.drop_column("tasks", "version_id")
    op.drop_column("tasks", "type")
    op.drop_table("resume_findings")
    op.drop_table("resume_versions")
    op.drop_table("resumes")
