from datetime import date
from typing import Any

from app.domain.content import ProjectKind
from app.models import Certification, Education, Experience, Profile, Project, Skill


def profile(**overrides: Any) -> Profile:
    values: dict[str, Any] = {
        "id": 1,
        "full_name": "Caio Dias",
        "email": "contact@example.com",
        "avatar_url": None,
        "about_image_url": None,
        "github_url": "https://github.com/example",
        "linkedin_url": None,
    }
    return Profile(**(values | overrides))


def experience(**overrides: Any) -> Experience:
    values: dict[str, Any] = {
        "id": 1,
        "company": "Acme",
        "start_date": date(2023, 12, 1),
        "end_date": None,
        "technologies": ["Python"],
        "sort_order": 0,
    }
    return Experience(**(values | overrides))


def project(**overrides: Any) -> Project:
    values: dict[str, Any] = {
        "id": 1,
        "slug": "olla-chat",
        "name": "Olla Chat",
        "kind": ProjectKind.PERSONAL,
        "url": None,
        "repository_url": "https://github.com/example/olla",
        "technologies": ["Laravel"],
        "featured": True,
        "sort_order": 0,
    }
    return Project(**(values | overrides))


def education(**overrides: Any) -> Education:
    values: dict[str, Any] = {
        "id": 1,
        "institution": "FATEC",
        "start_date": date(2017, 7, 1),
        "end_date": date(2021, 7, 1),
        "sort_order": 0,
    }
    return Education(**(values | overrides))


def certification(**overrides: Any) -> Certification:
    values: dict[str, Any] = {
        "id": 1,
        "name": "Some Certificate",
        "issuer": "Issuer",
        "issued_on": date(2025, 1, 1),
        "credential_url": None,
        "sort_order": 0,
    }
    return Certification(**(values | overrides))


def skill(**overrides: Any) -> Skill:
    values: dict[str, Any] = {"id": 1, "name": "Python", "sort_order": 0}
    return Skill(**(values | overrides))
