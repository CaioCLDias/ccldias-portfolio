from collections.abc import Mapping
from enum import StrEnum


class EntityType(StrEnum):
    PROFILE = "profile"
    EXPERIENCE = "experience"
    PROJECT = "project"
    EDUCATION = "education"
    CERTIFICATION = "certification"
    SKILL = "skill"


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
}
"""Single source of truth for which text fields of each entity live in the `translation` table."""
