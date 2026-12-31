"""Knowledge entries: cases that show how Caio solves technical problems.

An entry is public only once it is published *and* passes the publication gate at the time it is
read, so no later edit, translation or new deny term can put a blocked text in front of visitors.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.domain.locale import Locale


class KnowledgeKind(StrEnum):
    CASE_STUDY = "case_study"
    PROBLEM_SOLVED = "problem_solved"
    DECISION = "decision"
    LESSON = "lesson"


class KnowledgeStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


KNOWLEDGE_TEXTS = (
    "title",
    "setting",
    "role",
    "context",
    "problem",
    "approach",
    "result",
    "lesson",
)
REQUIRED_KNOWLEDGE_TEXTS = ("title", "setting", "role", "problem", "approach", "result")
TECHNIQUE_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class FindingReason(StrEnum):
    DENIED_TERM = "denied_term"
    SECRET = "secret"  # noqa: S105 - a finding reason, not a credential
    PLACEHOLDER = "placeholder"
    MISSING = "missing"


@dataclass(frozen=True, slots=True)
class Finding:
    """Why an entry cannot be public. `locale` is None for fields that are not translated."""

    field: str
    reason: FindingReason
    locale: Locale | None = None
    match: str | None = None


@dataclass(frozen=True, slots=True)
class DenyTerm:
    term: str
    match_case: bool = False


@dataclass(frozen=True, slots=True)
class KnowledgeDraft:
    """Everything the gate looks at: translated texts per locale plus the list fields."""

    texts: dict[Locale, dict[str, str]]
    technologies: tuple[str, ...]
    techniques: tuple[str, ...]
