"""chat question mode and answer

Revision ID: f38534c8f0bc
Revises: 3d1c9e7a2b40
Create Date: 2026-12-23 22:39:43.366187

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f38534c8f0bc"
down_revision: str | Sequence[str] | None = "3d1c9e7a2b40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. The mode of earlier questions was never recorded; they read as normal."""
    op.add_column(
        "chat_question",
        sa.Column(
            "mode",
            sa.Enum(
                "normal",
                "interview",
                name="chatmode",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="normal",
            nullable=False,
        ),
    )
    op.add_column("chat_question", sa.Column("answer", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("chat_question", "answer")
    op.drop_column("chat_question", "mode")
