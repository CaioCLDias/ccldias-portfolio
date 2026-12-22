from typing import Annotated

from fastapi import APIRouter, File, UploadFile, status

from app.api.admin_auth import CurrentAdmin, MutatingAdmin
from app.api.deps import MediaServiceDep
from app.schemas.errors import ErrorResponse
from app.schemas.media import MediaOut
from app.services.media import MAX_UPLOAD_BYTES

router = APIRouter(prefix="/media", tags=["admin-media"])


@router.get("")
def list_media(_: CurrentAdmin, service: MediaServiceDep) -> list[MediaOut]:
    return [MediaOut.model_validate(record) for record in service.list_recent()]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def upload_media(
    _: MutatingAdmin, service: MediaServiceDep, file: Annotated[UploadFile, File()]
) -> MediaOut:
    # One byte over the limit is enough for the service to refuse it; never read the rest.
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    return MediaOut.model_validate(service.upload(data))


@router.delete(
    "/{media_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def delete_media(media_id: int, _: MutatingAdmin, service: MediaServiceDep) -> None:
    service.delete(media_id)
