"""profile about image

Revision ID: 3d1c9e7a2b40
Revises: 5a616fad3f8b
Create Date: 2026-12-23 00:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3d1c9e7a2b40"
down_revision: str | Sequence[str] | None = "5a616fad3f8b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("profile", sa.Column("about_image_url", sa.String(length=500), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("profile", "about_image_url")
