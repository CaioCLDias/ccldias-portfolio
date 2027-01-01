"""The read side of the knowledge section: published cases, resolved into one locale."""

from collections.abc import Sequence
from typing import Protocol

from app.domain.content import EntityType
from app.domain.locale import Locale
from app.models import Experience, KnowledgeEntry
from app.repositories.content import ContentReader
from app.schemas.content import CaseOut
from app.services.localization import ContentLocalizer, LocalizedTexts


class VisibleEntries(Protocol):
    def visible(self) -> list[KnowledgeEntry]: ...


class PublishedCases:
    """Only entries that are published and pass the gate right now; drafts never leave here."""

    def __init__(
        self,
        entries: VisibleEntries,
        experiences: ContentReader[Experience],
        localizer: ContentLocalizer,
    ) -> None:
        self._entries = entries
        self._experiences = experiences
        self._localizer = localizer

    def cases(self, locale: Locale) -> list[CaseOut]:
        entries = self._entries.visible()
        if not entries:
            return []
        texts = self._localizer.texts_for(EntityType.KNOWLEDGE, [e.id for e in entries], locale)
        companies = self._companies()
        return [
            _case_out(entry, texts[entry.id], companies.get(entry.experience_id))
            for entry in entries
        ]

    def _companies(self) -> dict[int | None, str]:
        experiences: Sequence[Experience] = self._experiences.list_all()
        return {experience.id: experience.company for experience in experiences}


def _case_out(entry: KnowledgeEntry, t: LocalizedTexts, place: str | None) -> CaseOut:
    return CaseOut(
        slug=entry.slug,
        kind=entry.kind,
        title=t["title"],
        setting=t["setting"],
        place=place,
        start_date=entry.start_date,
        end_date=entry.end_date,
        role=t["role"],
        context=t["context"],
        problem=t["problem"],
        approach=t["approach"],
        result=t["result"],
        lesson=t["lesson"],
        technologies=list(entry.technologies),
        techniques=list(entry.techniques),
    )
