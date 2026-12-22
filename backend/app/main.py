from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.error_handlers import register_error_handlers
from app.api.rate_limit import limiter
from app.api.v1 import chat as chat_v1
from app.api.v1 import public as public_v1
from app.api.v1.admin.router import build_admin_router
from app.core.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    # API docs are only exposed outside production.
    docs_enabled = not settings.is_prod
    app = FastAPI(
        title="ccldias API",
        version=settings.app_version,
        docs_url="/api/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs_enabled else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        max_age=600,
    )

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(public_v1.router)
    app.include_router(chat_v1.router)
    app.include_router(build_admin_router())
    app.state.limiter = limiter
    return app


app = create_app()
