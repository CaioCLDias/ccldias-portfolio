from fastapi import APIRouter, Depends, Response

from app.api.deps import LocaleQuery, PublicContentDep
from app.domain.locale import DEFAULT_LOCALE as DEFAULT_LANG
from app.schemas.content import (
    CertificationOut,
    EducationOut,
    ExperienceOut,
    ProfileOut,
    ProjectOut,
    ResumeOut,
    SkillOut,
)
from app.schemas.errors import ErrorResponse

PUBLIC_CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300"


def public_cache(response: Response) -> None:
    response.headers["Cache-Control"] = PUBLIC_CACHE_CONTROL
    response.headers["Vary"] = "Accept-Encoding"


router = APIRouter(prefix="/api/v1", tags=["public"], dependencies=[Depends(public_cache)])


@router.get("/profile", responses={404: {"model": ErrorResponse}})
def get_profile(service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG) -> ProfileOut:
    return service.profile(lang)


@router.get("/experiences")
def list_experiences(
    service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG
) -> list[ExperienceOut]:
    return service.experiences(lang)


@router.get("/projects")
def list_projects(service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG) -> list[ProjectOut]:
    return service.projects(lang)


@router.get("/projects/{slug}", responses={404: {"model": ErrorResponse}})
def get_project(
    slug: str, service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG
) -> ProjectOut:
    return service.project(slug, lang)


@router.get("/education")
def list_education(
    service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG
) -> list[EducationOut]:
    return service.education(lang)


@router.get("/certifications")
def list_certifications(
    service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG
) -> list[CertificationOut]:
    return service.certifications(lang)


@router.get("/skills")
def list_skills(service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG) -> list[SkillOut]:
    return service.skills(lang)


@router.get("/resume", responses={404: {"model": ErrorResponse}})
def get_resume(service: PublicContentDep, lang: LocaleQuery = DEFAULT_LANG) -> ResumeOut:
    return service.resume(lang)
