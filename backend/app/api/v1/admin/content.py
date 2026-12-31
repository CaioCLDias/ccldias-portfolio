"""Admin CRUD for every content type, generated from one resource table."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from fastapi import APIRouter, Depends, status

from app.api.admin_auth import CurrentAdmin, MutatingAdmin
from app.api.deps import AdminContentDepsDep, DbSession
from app.domain.content import EntityType
from app.models import (
    Base,
    Certification,
    Education,
    Experience,
    KnowledgeEntry,
    Profile,
    Project,
    Skill,
)
from app.repositories.content import ContentStore, SqlAlchemyContentRepository
from app.schemas.admin_content import (
    CertificationFields,
    ContentIn,
    ContentOut,
    EducationFields,
    EntityFields,
    ExperienceFields,
    KnowledgeFields,
    ProfileFields,
    ProjectFields,
    SkillFields,
    TranslationOut,
)
from app.schemas.errors import ErrorResponse
from app.services.admin_content import (
    AdminContent,
    AdminContentService,
    ContentWrite,
)


@dataclass(frozen=True, slots=True)
class ContentResource:
    path: str
    entity_type: EntityType
    model: type[Base]
    fields: type[EntityFields]
    order_by: Callable[[], tuple[Any, ...]]


RESOURCES: tuple[ContentResource, ...] = (
    ContentResource("profile", EntityType.PROFILE, Profile, ProfileFields, lambda: (Profile.id,)),
    ContentResource(
        "experiences",
        EntityType.EXPERIENCE,
        Experience,
        ExperienceFields,
        lambda: (Experience.sort_order, Experience.start_date.desc()),
    ),
    ContentResource(
        "projects",
        EntityType.PROJECT,
        Project,
        ProjectFields,
        lambda: (Project.sort_order, Project.id),
    ),
    ContentResource(
        "education",
        EntityType.EDUCATION,
        Education,
        EducationFields,
        lambda: (Education.sort_order, Education.start_date.desc()),
    ),
    ContentResource(
        "certifications",
        EntityType.CERTIFICATION,
        Certification,
        CertificationFields,
        lambda: (Certification.sort_order, Certification.issued_on.desc()),
    ),
    ContentResource(
        "skills", EntityType.SKILL, Skill, SkillFields, lambda: (Skill.sort_order, Skill.name)
    ),
    ContentResource(
        "knowledge",
        EntityType.KNOWLEDGE,
        KnowledgeEntry,
        KnowledgeFields,
        lambda: (KnowledgeEntry.sort_order, KnowledgeEntry.start_date.desc()),
    ),
)

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}}


StoreFactory = Callable[[ContentResource], ContentStore[Any]]


def get_store_factory(session: DbSession) -> StoreFactory:
    return lambda r: SqlAlchemyContentRepository(session, r.model, *r.order_by())


def _typed(endpoint: Callable[..., Any], **annotations: Any) -> Callable[..., Any]:
    """FastAPI reads parameter types from annotations; the body type here is only known per
    resource at runtime, so it is set on the function before the route is registered."""
    endpoint.__annotations__.update(annotations)
    return endpoint


def content_router(resource: ContentResource) -> APIRouter:
    in_model: Any = ContentIn[resource.fields]  # type: ignore[name-defined]
    out_model: Any = ContentOut[resource.fields]  # type: ignore[name-defined]
    router = APIRouter(prefix=f"/{resource.path}", tags=[f"admin-{resource.path}"])

    def service(
        deps: AdminContentDepsDep, stores: StoreFactory = Depends(get_store_factory)
    ) -> AdminContentService[Any]:
        return AdminContentService(resource.entity_type, stores(resource), resource.model, deps)

    def to_out(item: AdminContent[Any]) -> Any:
        return out_model.model_validate(
            {
                "id": item.entity.id,
                "fields": resource.fields.model_validate(item.entity, from_attributes=True),
                "translations": [TranslationOut(**_public(asdict(t))) for t in item.translations],
            }
        )

    def to_write(body: Any) -> ContentWrite:
        return ContentWrite(fields=body.fields.model_dump(), locale=body.locale, texts=body.texts)

    @router.get("", response_model=list[out_model])
    def list_items(_: CurrentAdmin, svc: AdminContentService[Any] = Depends(service)) -> Any:
        return [to_out(item) for item in svc.list()]

    @router.get("/{item_id}", response_model=out_model, responses=NOT_FOUND)
    def get_item(
        item_id: int, _: CurrentAdmin, svc: AdminContentService[Any] = Depends(service)
    ) -> Any:
        return to_out(svc.get(item_id))

    def create_item(
        body: Any, admin: MutatingAdmin, svc: AdminContentService[Any] = Depends(service)
    ) -> Any:
        return to_out(svc.create(to_write(body), admin))

    def update_item(
        item_id: int,
        body: Any,
        admin: MutatingAdmin,
        svc: AdminContentService[Any] = Depends(service),
    ) -> Any:
        return to_out(svc.update(item_id, to_write(body), admin))

    router.add_api_route(
        "",
        _typed(create_item, body=in_model),
        methods=["POST"],
        response_model=out_model,
        status_code=status.HTTP_201_CREATED,
    )
    router.add_api_route(
        "/{item_id}",
        _typed(update_item, body=in_model),
        methods=["PUT"],
        response_model=out_model,
        responses=NOT_FOUND,
    )

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
    def delete_item(
        item_id: int, admin: MutatingAdmin, svc: AdminContentService[Any] = Depends(service)
    ) -> None:
        svc.delete(item_id, admin)

    return router


def _public(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k in TranslationOut.model_fields}
