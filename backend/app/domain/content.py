from collections.abc import Mapping
from enum import StrEnum

from app.domain.knowledge import KNOWLEDGE_TEXTS


class EntityType(StrEnum):
    PROFILE = "profile"
    EXPERIENCE = "experience"
    PROJECT = "project"
    EDUCATION = "education"
    CERTIFICATION = "certification"
    SKILL = "skill"
    KNOWLEDGE = "knowledge"


class TranslationSource(StrEnum):
    HUMAN = "human"
    MACHINE = "machine"


class ProjectKind(StrEnum):
    PERSONAL = "personal"
    WORK = "work"


TRANSLATABLE_FIELDS: Mapping[EntityType, tuple[str, ...]] = {
    EntityType.PROFILE: ("headline", "summary", "about"),
    EntityType.EXPERIENCE: ("title", "summary", "description"),
    EntityType.PROJECT: ("description", "details"),
    EntityType.EDUCATION: ("title", "description"),
    EntityType.CERTIFICATION: ("description",),
    EntityType.SKILL: ("category",),
    EntityType.KNOWLEDGE: KNOWLEDGE_TEXTS,
}
"""Single source of truth for which text fields of each entity live in the `translation` table."""
