"""Interview sessions and questions."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ref(name: str, table: str) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def upgrade() -> None:
    op.create_table(
        "interview_sessions", _id(), _ref("user_id", "users"), _ref("job_id", "jobs"),
        _ref("version_id", "resume_versions"), sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "interview_questions", _id(), _ref("session_id", "interview_sessions"),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("category", sa.String(20), nullable=False), sa.Column("text", sa.Text, nullable=False),
        sa.Column("follow_up", sa.Boolean, nullable=False),
        sa.Column("answer", sa.Text), sa.Column("feedback", JSONB),
    )
    for name, table in (("session_id", "interview_sessions"), ("question_id", "interview_questions")):
        op.add_column("tasks", sa.Column(name, sa.Uuid,
                                         sa.ForeignKey(f"{table}.id", ondelete="CASCADE"), index=True))


def downgrade() -> None:
    op.drop_column("tasks", "question_id")
    op.drop_column("tasks", "session_id")
    op.drop_table("interview_questions")
    op.drop_table("interview_sessions")
