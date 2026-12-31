"""Publishing knowledge entries and the deny list. Entry CRUD is in the generic content routes."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, status

from app.api.admin_auth import CurrentAdmin, MutatingAdmin
from app.api.deps import DenyListDep, KnowledgePublishingDep
from app.schemas.errors import ErrorResponse
from app.schemas.knowledge import DenyTermIn, DenyTermOut, FindingOut, PublicationReviewOut
from app.services.knowledge import PublicationReview

router = APIRouter(tags=["admin-knowledge"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}}
BLOCKED: dict[int | str, dict[str, Any]] = {**NOT_FOUND, 422: {"model": ErrorResponse}}


def _out(review: PublicationReview) -> PublicationReviewOut:
    return PublicationReviewOut(
        entry_id=review.entry_id,
        status=review.status,
        visible=review.visible,
        findings=[FindingOut(**asdict(f)) for f in review.findings],
    )


@router.get("/knowledge-reviews")
def list_reviews(_: CurrentAdmin, service: KnowledgePublishingDep) -> list[PublicationReviewOut]:
    return [_out(review) for review in service.reviews()]


@router.get("/knowledge/{entry_id}/review", responses=NOT_FOUND)
def review_entry(
    entry_id: int, _: CurrentAdmin, service: KnowledgePublishingDep
) -> PublicationReviewOut:
    return _out(service.review(entry_id))


@router.post("/knowledge/{entry_id}/publish", responses=BLOCKED)
def publish_entry(
    entry_id: int, admin: MutatingAdmin, service: KnowledgePublishingDep
) -> PublicationReviewOut:
    return _out(service.publish(entry_id, admin))


@router.post("/knowledge/{entry_id}/unpublish", responses=NOT_FOUND)
def unpublish_entry(
    entry_id: int, admin: MutatingAdmin, service: KnowledgePublishingDep
) -> PublicationReviewOut:
    return _out(service.unpublish(entry_id, admin))


@router.get("/knowledge-deny-terms")
def list_deny_terms(_: CurrentAdmin, service: DenyListDep) -> list[DenyTermOut]:
    return [DenyTermOut.model_validate(term) for term in service.list()]


@router.post(
    "/knowledge-deny-terms",
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def add_deny_term(body: DenyTermIn, admin: MutatingAdmin, service: DenyListDep) -> DenyTermOut:
    return DenyTermOut.model_validate(service.add(body.term, body.match_case, body.note, admin))


@router.delete(
    "/knowledge-deny-terms/{term_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND
)
def remove_deny_term(term_id: int, admin: MutatingAdmin, service: DenyListDep) -> None:
    service.remove(term_id, admin)
