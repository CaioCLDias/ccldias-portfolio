import pytest

from app.domain.knowledge import DenyTerm, Finding, FindingReason, KnowledgeDraft
from app.domain.locale import Locale
from app.services.knowledge_gate import DenyTermScanner, PublicationGate

COMPLETE = {
    "title": "How to keep a slow dependency from stopping the whole API?",
    "setting": "a delivery platform",
    "role": "diagnosis and implementation",
    "problem": "An HTTP client had no timeout.",
    "approach": "Set connect and read timeouts and split the worker pools.",
    "result": "A slow dependency now affects one pool only.",
}


def draft(
    pt: dict[str, str] | None = None,
    en: dict[str, str] | None = None,
    technologies: tuple[str, ...] = ("PHP-FPM",),
    techniques: tuple[str, ...] = ("timeouts",),
) -> KnowledgeDraft:
    return KnowledgeDraft(
        {Locale.PT: {**COMPLETE, **(pt or {})}, Locale.EN: {**COMPLETE, **(en or {})}},
        technologies,
        techniques,
    )


def gate(*terms: DenyTerm) -> PublicationGate:
    return PublicationGate(terms, list(Locale))


def fake(*parts: str) -> str:
    """Joins a fake credential at runtime, so secret scanners never see one in the source."""
    return "".join(parts)


def test_a_complete_clean_entry_has_no_findings() -> None:
    assert gate(DenyTerm("Acme")).check(draft()) == []


def test_every_required_text_is_needed_in_both_languages() -> None:
    findings = gate().check(
        KnowledgeDraft(
            {Locale.PT: COMPLETE, Locale.EN: {**COMPLETE, "result": "  "}}, ("Go",), ("x",)
        )
    )

    assert findings == [Finding("result", FindingReason.MISSING, Locale.EN)]


def test_technologies_and_techniques_are_required() -> None:
    findings = gate().check(draft(technologies=(), techniques=()))

    assert findings == [
        Finding("technologies", FindingReason.MISSING),
        Finding("techniques", FindingReason.MISSING),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Worked with ACME on the sync.",
        "Na acmé, o fluxo mudou.",
        "acme's gateway",
    ],
)
def test_deny_terms_match_regardless_of_case_and_accents(text: str) -> None:
    findings = gate(DenyTerm("Acme")).check(draft(en={"context": text}))

    assert findings == [Finding("context", FindingReason.DENIED_TERM, Locale.EN, "Acme")]


def test_deny_terms_match_whole_words_only() -> None:
    assert gate(DenyTerm("Acme")).check(draft(en={"context": "Acmeville is a town"})) == []


def test_a_case_sensitive_term_leaves_ordinary_words_alone() -> None:
    term = DenyTerm("Just", match_case=True)

    assert gate(term).check(draft(en={"context": "It just worked."})) == []
    assert gate(term).check(draft(en={"context": "At Just, it worked."})) == [
        Finding("context", FindingReason.DENIED_TERM, Locale.EN, "Just")
    ]


def test_deny_terms_are_checked_in_lists_too() -> None:
    findings = gate(DenyTerm("Acme")).check(draft(technologies=("Acme SDK",)))

    assert findings == [Finding("technologies", FindingReason.DENIED_TERM, None, "Acme")]


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        (fake("-----BEGIN RSA ", "PRIVATE KEY-----"), "private_key"),
        (fake("AK", "IA", "ABCDEFGHIJKLMNOP"), "aws_key"),
        (fake("gh", "p_", "abcdefghijklmnopqrstuvwxyz0123"), "github_token"),
        (fake("xoxb", "-1234567890-abcdef"), "slack_token"),
        (fake("sk", "-ant-abcdefghijklmnop1234"), "api_key"),
        (fake("eyJhbGciOiJIUzI1NiJ9", ".eyJzdWIiOiIxMjM0NTYifQ", ".c2lnbmF0dXJlLXZhbHVl"), "jwt"),
        (fake("Authorization: Bearer ", "abcdefghijklmnop1234"), "bearer"),
        ("the host at 10.0.12.7", "ip_address"),
        ("write to ops@example.com", "email"),
        ("see https://internal.example.com/runbook", "url"),
    ],
)
def test_secrets_and_identifiers_are_reported_by_kind_never_by_value(text: str, kind: str) -> None:
    findings = gate().check(draft(pt={"approach": text}))

    assert Finding("approach", FindingReason.SECRET, Locale.PT, kind) in findings
    assert all(text not in (f.match or "") for f in findings)


@pytest.mark.parametrize("text", ["[preencher: situação]", "[Fill in]", "[TODO later]"])
def test_placeholders_block_publication(text: str) -> None:
    findings = gate().check(draft(pt={"lesson": text}))

    assert findings == [Finding("lesson", FindingReason.PLACEHOLDER, Locale.PT)]


def test_blank_deny_terms_are_ignored() -> None:
    assert gate(DenyTerm("  ")).check(draft()) == []


def test_the_scanner_finds_whole_terms_in_free_text() -> None:
    scanner = DenyTermScanner([DenyTerm("Integração Bancária"), DenyTerm("PIM", match_case=True)])

    assert scanner.find("Built on the INTEGRACAO BANCARIA, with pim.") == ["Integração Bancária"]
    assert scanner.find("The PIM service.") == ["PIM"]
    assert scanner.find("Nothing here.") == []
