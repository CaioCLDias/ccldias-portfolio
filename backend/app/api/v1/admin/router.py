from fastapi import APIRouter, Depends, Response

from app.api.v1.admin import auth, chat_questions, knowledge, media, translations
from app.api.v1.admin.content import RESOURCES, content_router


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def build_admin_router() -> APIRouter:
    """Fresh router per app instance, so routes are never registered twice."""
    router = APIRouter(prefix="/api/v1/admin", dependencies=[Depends(no_store)])
    router.include_router(auth.router)
    router.include_router(translations.router)
    router.include_router(media.router)
    router.include_router(chat_questions.router)
    router.include_router(knowledge.router)
    for resource in RESOURCES:
        router.include_router(content_router(resource))
    return router
