"""knowledge entries

Revision ID: 9c4e1a7d2f60
Revises: 7b2e4c91d0a5
Create Date: 2026-12-31 13:52:03.831215

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c4e1a7d2f60"
down_revision: str | Sequence[str] | None = "7b2e4c91d0a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENTITY_TYPES = ("profile", "experience", "project", "education", "certification", "skill")


def _entity_type_check(values: Sequence[str]) -> None:
    """Translations of the new type need the CHECK on `translation.entity_type` to allow it."""
    op.drop_constraint(op.f("ck_translation_entitytype"), "translation", type_="check")
    allowed = ", ".join(f"'{value}'" for value in values)
    op.create_check_constraint(
        op.f("ck_translation_entitytype"), "translation", f"entity_type IN ({allowed})"
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "knowledge_deny_term",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("term", sa.String(length=120), nullable=False),
        sa.Column("match_case", sa.Boolean(), nullable=False),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_deny_term")),
        sa.UniqueConstraint("term", name=op.f("uq_knowledge_deny_term_term")),
    )
    op.create_table(
        "knowledge_entry",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "case_study",
                "problem_solved",
                "decision",
                "lesson",
                name="knowledgekind",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "draft",
                "published",
                name="knowledgestatus",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("technologies", postgresql.ARRAY(sa.String(length=50)), nullable=False),
        sa.Column("techniques", postgresql.ARRAY(sa.String(length=50)), nullable=False),
        sa.Column("experience_id", sa.Integer(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["experience_id"],
            ["experience.id"],
            name=op.f("fk_knowledge_entry_experience_id_experience"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_entry")),
        sa.UniqueConstraint("slug", name=op.f("uq_knowledge_entry_slug")),
    )
    op.create_index(
        op.f("ix_knowledge_entry_experience_id"), "knowledge_entry", ["experience_id"], unique=False
    )
    _entity_type_check((*ENTITY_TYPES, "knowledge"))


def downgrade() -> None:
    """Downgrade schema. Translations of knowledge entries go with them."""
    op.execute("DELETE FROM translation WHERE entity_type = 'knowledge'")
    _entity_type_check(ENTITY_TYPES)
    op.drop_index(op.f("ix_knowledge_entry_experience_id"), table_name="knowledge_entry")
    op.drop_table("knowledge_entry")
    op.drop_table("knowledge_deny_term")
