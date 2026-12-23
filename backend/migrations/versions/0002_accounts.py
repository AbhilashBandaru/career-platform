"""Users, sessions and audit events."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _time(name: str, nullable: bool = False, default: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable,
                     server_default=sa.func.now() if default else None)


def _owner() -> sa.Column:
    return sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def upgrade() -> None:
    op.create_table(
        "users", _id(),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        _time("created_at"), _time("updated_at"),
    )
    op.create_table(
        "sessions", _id(), _owner(),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        _time("created_at"), _time("expires_at", default=False),
        _time("revoked_at", nullable=True, default=False),
    )
    op.create_table(
        "audit_events", _id(), _owner(),
        sa.Column("action", sa.String(50), nullable=False),
        _time("created_at"),
    )


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("sessions")
    op.drop_table("users")
