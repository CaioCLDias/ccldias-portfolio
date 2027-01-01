"""chat question flagged

Revision ID: 4d8b2f6a1c93
Revises: 9c4e1a7d2f60
Create Date: 2026-12-31 19:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4d8b2f6a1c93"
down_revision: str | Sequence[str] | None = "9c4e1a7d2f60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. Earlier answers were never scanned, so they start unflagged."""
    op.add_column(
        "chat_question",
        sa.Column("flagged", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(op.f("ix_chat_question_flagged"), "chat_question", ["flagged"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_chat_question_flagged"), table_name="chat_question")
    op.drop_column("chat_question", "flagged")
