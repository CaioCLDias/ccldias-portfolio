"""Dependency wiring: the only place where concrete implementations are chosen."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.database import SqlAlchemyDatabaseProbe, get_engine
from app.services.health import DatabaseProbe, HealthService

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_database_probe() -> DatabaseProbe:
    return SqlAlchemyDatabaseProbe(get_engine())


def get_health_service(
    settings: SettingsDep,
    database: Annotated[DatabaseProbe, Depends(get_database_probe)],
) -> HealthService:
    return HealthService(version=settings.app_version, database=database)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
