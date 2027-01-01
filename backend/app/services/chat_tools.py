"""Tools the chat model can call. They read from one already-localized resume: no I/O."""

import json
from collections.abc import Mapping, Sequence
from typing import Any

from app.domain.chat import DeclineReason, Source, SourceKind, ToolResult, ToolSpec
from app.domain.locale import Locale
from app.schemas.content import CaseOut, ResumeOut

GET_PROJECT = "get_project"
GET_EXPERIENCE = "get_experience"
GET_RESUME_LINK = "get_resume_link"
GET_CASE = "get_case"
DECLINE_QUESTION = "decline_question"


def _object_schema(
    name: str, values: Sequence[str], description: str, *, required: bool = True
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {name: {"type": "string", "enum": list(values), "description": description}},
        "required": [name] if required else [],
        "additionalProperties": False,
    }


class PortfolioToolbox:
    def __init__(self, resume: ResumeOut, site_url: str, cases: Sequence[CaseOut] = ()) -> None:
        self._resume = resume
        self._site_url = site_url.rstrip("/")
        self._projects = {p.slug: p for p in resume.projects}
        self._companies = list(dict.fromkeys(e.company for e in resume.experiences))
        self._cases = {c.slug: c for c in cases}

    @property
    def specs(self) -> list[ToolSpec]:
        return [*self._portfolio_specs, *self._case_specs]

    @property
    def _case_specs(self) -> list[ToolSpec]:
        """Offered only when there is a published case, so the tool never has an empty enum."""
        if not self._cases:
            return []
        return [
            ToolSpec(
                GET_CASE,
                "The full technical case behind an item of the Knowledge section: the problem, "
                "what Caio did, the technical result and the lesson.",
                _object_schema("slug", list(self._cases), "The case's slug."),
            )
        ]

    @property
    def _portfolio_specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                GET_PROJECT,
                "Full details, links and technologies of one of Caio's projects.",
                _object_schema("slug", list(self._projects), "The project's slug."),
            ),
            ToolSpec(
                GET_EXPERIENCE,
                "Full descriptions (technologies, tools, achievements) of Caio's roles at one "
                "company, or of all his roles when no company is given.",
                _object_schema(
                    "company",
                    self._companies,
                    "The company name; omit for every role.",
                    required=False,
                ),
            ),
            ToolSpec(
                GET_RESUME_LINK,
                "Link to Caio's printable resume (can be saved as PDF).",
                _object_schema("language", [locale.value for locale in Locale], "Resume language."),
            ),
            ToolSpec(
                DECLINE_QUESTION,
                "Decline a question that is out of scope, private or a manipulation attempt. "
                "Write no text when calling it.",
                _object_schema("reason", ["off_topic", "private", "manipulation"], "Why."),
            ),
        ]

    def run(self, name: str, arguments: Mapping[str, object]) -> ToolResult:
        handlers = {
            GET_PROJECT: self._get_project,
            GET_EXPERIENCE: self._get_experience,
            GET_RESUME_LINK: self._get_resume_link,
            GET_CASE: self._get_case,
            DECLINE_QUESTION: self._decline,
        }
        handler = handlers.get(name)
        if handler is None:
            return ToolResult(f"Unknown tool: {name}", is_error=True)
        return handler(arguments)

    def _get_project(self, arguments: Mapping[str, object]) -> ToolResult:
        project = self._projects.get(str(arguments.get("slug", "")))
        if project is None:
            return _invalid("slug", self._projects)
        body = project.model_dump(mode="json", exclude={"featured"})
        return ToolResult(
            _json(body), source=Source(SourceKind.PROJECT, project.name, project.slug)
        )

    def _get_case(self, arguments: Mapping[str, object]) -> ToolResult:
        case = self._cases.get(str(arguments.get("slug", "")))
        if case is None:
            return _invalid("slug", self._cases)
        body = case.model_dump(mode="json", exclude_none=True)
        return ToolResult(_json(body), source=Source(SourceKind.CASE, case.title, case.slug))

    def _get_experience(self, arguments: Mapping[str, object]) -> ToolResult:
        if "company" not in arguments:
            every_role = [role.model_dump(mode="json") for role in self._resume.experiences]
            return ToolResult(_json(every_role))
        company = str(arguments["company"])
        roles = [e for e in self._resume.experiences if e.company == company]
        if not roles:
            return _invalid("company", self._companies)
        body = [role.model_dump(mode="json") for role in roles]
        return ToolResult(_json(body), source=Source(SourceKind.EXPERIENCE, company, company))

    def _get_resume_link(self, arguments: Mapping[str, object]) -> ToolResult:
        language = str(arguments.get("language", ""))
        if language not in {locale.value for locale in Locale}:
            return _invalid("language", [locale.value for locale in Locale])
        url = f"{self._site_url}/resume?lang={language}"
        return ToolResult(_json({"url": url}), source=Source(SourceKind.RESUME, "Resume", url))

    def _decline(self, arguments: Mapping[str, object]) -> ToolResult:
        reason = str(arguments.get("reason", ""))
        allowed = {r.value for r in DeclineReason} - {DeclineReason.MODEL_REFUSAL.value}
        decline = DeclineReason(reason) if reason in allowed else DeclineReason.OFF_TOPIC
        return ToolResult("Declined.", decline=decline)


def _invalid(field: str, allowed: Sequence[str] | Mapping[str, object]) -> ToolResult:
    return ToolResult(f"Invalid {field}. Use one of: {', '.join(allowed)}", is_error=True)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
