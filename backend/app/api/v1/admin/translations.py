from dataclasses import asdict

from fastapi import APIRouter

from app.api.admin_auth import MutatingAdmin
from app.api.deps import TranslationReviewDep
from app.schemas.admin_content import TranslationOut
from app.schemas.errors import ErrorResponse

router = APIRouter(prefix="/translations", tags=["admin-translations"])


@router.post("/{translation_id}/review", responses={404: {"model": ErrorResponse}})
def review_translation(
    translation_id: int, admin: MutatingAdmin, service: TranslationReviewDep
) -> TranslationOut:
    record = service.review(translation_id, admin)
    return TranslationOut.model_validate(
        {k: v for k, v in asdict(record).items() if k in TranslationOut.model_fields}
    )
