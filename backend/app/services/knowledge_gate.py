"""The publication gate: decides whether a knowledge entry is safe to show to visitors.

It is deliberately strict and deterministic. A false positive only asks Caio to reword or remove a
term; a false negative could leak an employer's or a client's detail.
"""

import re
import unicodedata
from collections.abc import Iterable, Iterator, Sequence

from app.domain.knowledge import (
    REQUIRED_KNOWLEDGE_TEXTS,
    DenyTerm,
    Finding,
    FindingReason,
    KnowledgeDraft,
)
from app.domain.locale import Locale

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,})")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer", re.compile(r"\bbearer\s+[A-Za-z0-9._~+/-]{16,}", re.IGNORECASE)),
    ("ip_address", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("url", re.compile(r"\b(?:https?|ftp)://\S+", re.IGNORECASE)),
)
"""Entries describe techniques in prose: none of these ever belongs in one."""

PLACEHOLDER = re.compile(r"\[\s*(?:preencher|fill in|todo|tbd)[^\]]*\]", re.IGNORECASE)


def _fold(text: str) -> str:
    """Case- and accent-insensitive form: "Integração" and "INTEGRACAO" compare equal."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


class _TermMatcher:
    def __init__(self, term: DenyTerm) -> None:
        self.term = term.term
        self._match_case = term.match_case
        needle = term.term if term.match_case else _fold(term.term)
        self._pattern = re.compile(rf"(?<!\w){re.escape(needle)}(?!\w)")

    def found_in(self, text: str) -> bool:
        haystack = unicodedata.normalize("NFKC", text) if self._match_case else _fold(text)
        return self._pattern.search(haystack) is not None


class DenyTermScanner:
    """Finds deny-list terms in free text: whole words, ignoring case and accents unless a term
    asks for an exact case."""

    def __init__(self, terms: Iterable[DenyTerm]) -> None:
        self._matchers = [_TermMatcher(t) for t in terms if t.term.strip()]

    def find(self, text: str) -> list[str]:
        return [matcher.term for matcher in self._matchers if matcher.found_in(text)]


class PublicationGate:
    """Checks a draft against the deny list, secret patterns, placeholders and missing texts."""

    def __init__(self, deny_terms: Iterable[DenyTerm], locales: Sequence[Locale]) -> None:
        self._scanner = DenyTermScanner(deny_terms)
        self._locales = tuple(locales)

    def check(self, draft: KnowledgeDraft) -> list[Finding]:
        findings: list[Finding] = []
        for locale in self._locales:
            texts = draft.texts.get(locale, {})
            findings += self._missing(texts, locale)
            for name, value in sorted(texts.items()):
                findings += self._scan(name, value, locale)
        for name, values in (
            ("technologies", draft.technologies),
            ("techniques", draft.techniques),
        ):
            if not values:
                findings.append(Finding(name, FindingReason.MISSING))
            for value in values:
                findings += self._scan(name, value, None)
        return findings

    @staticmethod
    def _missing(texts: dict[str, str], locale: Locale) -> Iterator[Finding]:
        for name in REQUIRED_KNOWLEDGE_TEXTS:
            if not texts.get(name, "").strip():
                yield Finding(name, FindingReason.MISSING, locale)

    def _scan(self, name: str, value: str, locale: Locale | None) -> Iterator[Finding]:
        for term in self._scanner.find(value):
            yield Finding(name, FindingReason.DENIED_TERM, locale, term)
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(value):
                yield Finding(name, FindingReason.SECRET, locale, kind)
        if PLACEHOLDER.search(value):
            yield Finding(name, FindingReason.PLACEHOLDER, locale)
