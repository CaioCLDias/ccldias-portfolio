"""Converts the old static-site JSON files (Portuguese) into content to seed the database."""

import html
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.domain.content import EntityType, ProjectKind

_MONTHS = {
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}  # fmt: skip
_ONGOING = {"presente", "atual", ""}


@dataclass(frozen=True, slots=True)
class SeedItem:
    entity_type: EntityType
    fields: dict[str, Any]
    texts: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProfileSeed:
    full_name: str
    email: str
    headline: str
    github_url: str | None = None
    linkedin_url: str | None = None


def month_start(month: str, year: str) -> date | None:
    """`("Dez", "2023")` → 2023-12-01; `("Presente", "")` → None (ongoing)."""
    if month.strip().lower() in _ONGOING or not year.strip():
        return None
    return date(int(year), _MONTHS[month.strip().lower()[:3]], 1)


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def html_to_text(markup: str) -> str:
    """The old site stored the about text as HTML; content is plain text, paragraphs split by
    blank lines."""
    text = re.sub(r"<br\s*/?>", "\n", markup, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n\n", text, flags=re.IGNORECASE)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = [line.strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _required_start(entry: Mapping[str, str]) -> date:
    start = month_start(entry["startMonth"], entry["startYear"])
    if start is None:
        raise ValueError(f"Entry without a start date: {entry}")
    return start


def _texts(**values: str | None) -> dict[str, str]:
    return {k: v.strip() for k, v in values.items() if v and v.strip()}


def profile_item(about: Mapping[str, str], seed: ProfileSeed) -> SeedItem:
    return SeedItem(
        EntityType.PROFILE,
        {
            "full_name": seed.full_name,
            "email": seed.email,
            "avatar_url": None,
            "about_image_url": None,
            "github_url": seed.github_url,
            "linkedin_url": seed.linkedin_url,
        },
        _texts(
            headline=seed.headline,
            summary=about.get("summary"),
            about=html_to_text(about.get("text") or ""),
        ),
    )


def experience_items(entries: Sequence[Mapping[str, str]]) -> list[SeedItem]:
    return [
        SeedItem(
            EntityType.EXPERIENCE,
            {
                "company": e["company"],
                "start_date": _required_start(e),
                "end_date": month_start(e["endMonth"], e["endYear"]),
                "technologies": [],
                "sort_order": order,
            },
            _texts(
                title=e.get("title"), summary=e.get("summary"), description=e.get("description")
            ),
        )
        for order, e in enumerate(entries)
    ]


def project_items(entries: Sequence[Mapping[str, str]]) -> list[SeedItem]:
    return [
        SeedItem(
            EntityType.PROJECT,
            {
                "slug": slugify(p["name"]),
                "name": p["name"],
                "kind": ProjectKind(p.get("type") or ProjectKind.PERSONAL),
                "url": p.get("url") or None,
                "repository_url": p.get("repository") or None,
                "technologies": [],
                "featured": order < 3,
                "sort_order": order,
            },
            _texts(description=p.get("description"), details=p.get("details")),
        )
        for order, p in enumerate(entries)
    ]


def education_items(entries: Sequence[Mapping[str, str]]) -> list[SeedItem]:
    return [
        SeedItem(
            EntityType.EDUCATION,
            {
                "institution": e["institution"],
                "start_date": _required_start(e),
                "end_date": month_start(e["endMonth"], e["endYear"]),
                "sort_order": order,
            },
            _texts(title=e.get("title"), description=e.get("description")),
        )
        for order, e in enumerate(entries)
    ]
