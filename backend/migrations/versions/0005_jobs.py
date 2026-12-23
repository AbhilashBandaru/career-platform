"""Jobs and job matches."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ref(name: str, table: str) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "jobs", _id(), _ref("user_id", "users"),
        sa.Column("raw_text", sa.Text, nullable=False), sa.Column("data", JSONB),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(20), nullable=False), _created(),
    )
    op.create_table(
        "job_matches", _id(), _ref("job_id", "jobs"), _ref("version_id", "resume_versions"),
        sa.Column("result", JSONB, nullable=False),
        sa.Column("scoring_version", sa.String(10), nullable=False), _created(),
    )
    op.add_column("tasks", sa.Column("job_id", sa.Uuid,
                                     sa.ForeignKey("jobs.id", ondelete="CASCADE"), index=True))


def downgrade() -> None:
    op.drop_column("tasks", "job_id")
    op.drop_table("job_matches")
    op.drop_table("jobs")
