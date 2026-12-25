"""Career goals and roadmap items."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ref(name: str, table: str) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def upgrade() -> None:
    op.create_table(
        "goals", _id(), _ref("user_id", "users"),
        sa.Column("target_role", sa.String(100), nullable=False),
        sa.Column("hours_per_week", sa.Integer, nullable=False),
        sa.Column("deadline", sa.Date, nullable=False),
        sa.Column("extra_skills", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "roadmap_items", _id(), _ref("goal_id", "goals"),
        sa.Column("position", sa.Integer, nullable=False), sa.Column("skill", sa.String(60), nullable=False),
        sa.Column("hours", sa.Integer, nullable=False), sa.Column("week", sa.Integer),
        sa.Column("reason", sa.String(300), nullable=False), sa.Column("url", sa.String(200), nullable=False),
        sa.Column("tasks", JSONB, nullable=False), sa.Column("tailored", sa.Boolean, nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True)),
    )
    op.add_column("tasks", sa.Column("goal_id", sa.Uuid,
                                     sa.ForeignKey("goals.id", ondelete="CASCADE"), index=True))


def downgrade() -> None:
    op.drop_column("tasks", "goal_id")
    op.drop_table("roadmap_items")
    op.drop_table("goals")
