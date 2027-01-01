import json

from app.domain.chat import DeclineReason, Source, SourceKind
from app.services.chat_tools import PortfolioToolbox
from tests.fakes.chat import case, resume


def toolbox() -> PortfolioToolbox:
    return PortfolioToolbox(resume(), "https://ccldias.example/")


def test_tool_inputs_are_limited_to_existing_content() -> None:
    schemas = {spec.name: spec.input_schema for spec in toolbox().specs}

    assert schemas["get_project"]["properties"]["slug"]["enum"] == ["olla-chat", "asp"]
    assert schemas["get_experience"]["properties"]["company"]["enum"] == ["Acme", "Globex"]
    assert all(schema["additionalProperties"] is False for schema in schemas.values())


def test_get_project_returns_details_and_cites_the_project() -> None:
    result = toolbox().run("get_project", {"slug": "olla-chat"})

    assert json.loads(result.content)["details"] == "Olla Chat details."
    assert result.source == Source(SourceKind.PROJECT, "Olla Chat", "olla-chat")


def test_get_experience_returns_every_role_at_the_company() -> None:
    result = toolbox().run("get_experience", {"company": "Acme"})

    assert [role["title"] for role in json.loads(result.content)] == ["Software Engineer", "Intern"]
    assert result.source == Source(SourceKind.EXPERIENCE, "Acme", "Acme")


def test_get_resume_link_points_at_the_site() -> None:
    result = toolbox().run("get_resume_link", {"language": "pt"})

    assert json.loads(result.content) == {"url": "https://ccldias.example/resume?lang=pt"}


def test_invalid_arguments_and_unknown_tools_are_errors_for_the_model() -> None:
    box = toolbox()

    for name, arguments in [
        ("get_project", {"slug": "nope"}),
        ("get_experience", {"company": "Initech"}),
        ("get_resume_link", {"language": "de"}),
        ("delete_everything", {}),
    ]:
        result = box.run(name, arguments)
        assert result.is_error and result.source is None and not result.ends_turn


def test_decline_ends_the_turn_with_a_known_reason() -> None:
    box = toolbox()

    assert box.run("decline_question", {"reason": "private"}).decline is DeclineReason.PRIVATE
    assert box.run("decline_question", {"reason": "??"}).decline is DeclineReason.OFF_TOPIC


def test_get_experience_without_a_company_returns_every_role() -> None:
    result = toolbox().run("get_experience", {})

    assert not result.is_error and result.source is None
    assert [role["company"] for role in json.loads(result.content)] == ["Acme", "Acme", "Globex"]


def test_get_case_is_offered_only_when_a_case_is_published() -> None:
    with_cases = PortfolioToolbox(resume(), "https://ccldias.example/", [case()])

    assert "get_case" not in {spec.name for spec in toolbox().specs}
    schemas = {spec.name: spec.input_schema for spec in with_cases.specs}
    assert schemas["get_case"]["properties"]["slug"]["enum"] == ["graceful-deploys"]


def test_get_case_returns_the_case_without_empty_fields_and_cites_it() -> None:
    result = PortfolioToolbox(resume(), "https://ccldias.example/", [case()]).run(
        "get_case", {"slug": "graceful-deploys"}
    )

    body = json.loads(result.content)
    assert body["result"] == "Deploys stopped dropping in-flight requests."
    assert "place" not in body
    assert result.source == Source(
        SourceKind.CASE, "How to deploy without dropping requests?", "graceful-deploys"
    )


def test_an_unknown_case_is_an_error_for_the_model() -> None:
    result = PortfolioToolbox(resume(), "https://ccldias.example/", [case()]).run(
        "get_case", {"slug": "nope"}
    )

    assert result.is_error
    assert "graceful-deploys" in result.content
