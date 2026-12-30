"""chat answer rating

Revision ID: 7b2e4c91d0a5
Revises: f38534c8f0bc
Create Date: 2026-12-28 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7b2e4c91d0a5"
down_revision: str | Sequence[str] | None = "f38534c8f0bc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. Earlier questions have no token, so they cannot be rated."""
    op.add_column("chat_question", sa.Column("feedback_token", sa.String(length=64), nullable=True))
    op.add_column(
        "chat_question",
        sa.Column(
            "rating",
            sa.Enum(
                "up", "down", name="rating", native_enum=False, create_constraint=True, length=10
            ),
            nullable=True,
        ),
    )
    op.create_unique_constraint(
        op.f("uq_chat_question_feedback_token"), "chat_question", ["feedback_token"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("uq_chat_question_feedback_token"), "chat_question", type_="unique")
    op.drop_column("chat_question", "rating")
    op.drop_column("chat_question", "feedback_token")
