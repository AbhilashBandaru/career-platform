"""Collections, documents, searchable chunks and questions."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ref(name: str, table: str) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table("collections", _id(), _ref("user_id", "users"),
                    sa.Column("name", sa.String(100), nullable=False), _created())
    op.create_table("documents", _id(), _ref("collection_id", "collections"), _ref("file_id", "files"),
                    _created(), sa.UniqueConstraint("collection_id", "file_id", name="uq_document_file"))
    op.execute("""
        CREATE TABLE chunks (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            page integer NOT NULL,
            text text NOT NULL,
            embedding vector(384) NOT NULL,
            search tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED
        )""")
    op.execute("CREATE INDEX ix_chunks_document_id ON chunks (document_id)")
    op.execute("CREATE INDEX ix_chunks_search ON chunks USING gin (search)")
    op.create_table("messages", _id(), _ref("collection_id", "collections"),
                    sa.Column("question", sa.Text, nullable=False), sa.Column("answer", sa.Text),
                    sa.Column("citations", JSONB), _created())
    for name, table in (("document_id", "documents"), ("message_id", "messages")):
        op.add_column("tasks", sa.Column(name, sa.Uuid,
                                         sa.ForeignKey(f"{table}.id", ondelete="CASCADE"), index=True))


def downgrade() -> None:
    op.drop_column("tasks", "message_id")
    op.drop_column("tasks", "document_id")
    for table in ("messages", "chunks", "documents", "collections"):
        op.drop_table(table)
