from sqlalchemy import Boolean, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.models.base import Base, TimestampMixin, str_enum


class Translation(TimestampMixin, Base):
    """One translated text field of one content entity in one locale."""

    __tablename__ = "translation"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "locale", "field"),
        Index("ix_translation_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[EntityType] = mapped_column(str_enum(EntityType))
    entity_id: Mapped[int] = mapped_column(Integer)
    locale: Mapped[Locale] = mapped_column(str_enum(Locale, length=5))
    field: Mapped[str] = mapped_column(String(50))
    value: Mapped[str] = mapped_column(Text)
    source: Mapped[TranslationSource] = mapped_column(str_enum(TranslationSource))
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
