from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text, false, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.chat import ChatMode, Rating
from app.domain.locale import Locale
from app.models.base import Base, str_enum


class ChatQuestion(Base):
    """One visitor question, kept to improve the content. No IP: only a daily-rotating hash."""

    __tablename__ = "chat_question"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    locale: Mapped[Locale] = mapped_column(str_enum(Locale, length=5))
    mode: Mapped[ChatMode] = mapped_column(
        str_enum(ChatMode, length=20), server_default=ChatMode.NORMAL.value
    )
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    ip_hash: Mapped[str] = mapped_column(String(64), index=True)
    outcome: Mapped[str] = mapped_column(String(20))
    decline_reason: Mapped[str | None] = mapped_column(String(20))
    tools: Mapped[list[str]] = mapped_column(JSONB, default=list)
    usage: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    latency_ms: Mapped[int] = mapped_column(Integer)
    feedback_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    rating: Mapped[Rating | None] = mapped_column(str_enum(Rating, length=10))
    flagged: Mapped[bool] = mapped_column(Boolean, server_default=false(), index=True)
    """The answer contained a deny-list term: Caio reviews it the same day."""
