from fastapi import APIRouter, Response, status

from app.api.deps import HealthServiceDep
from app.schemas.health import HealthOut, ReadinessOut

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("", response_model=HealthOut)
def liveness(service: HealthServiceDep) -> HealthOut:
    """Liveness probe: the process is up. Does not touch the database."""
    report = service.liveness()
    return HealthOut(status="ok", version=report.version)


@router.get("/ready", response_model=ReadinessOut)
def readiness(service: HealthServiceDep, response: Response) -> ReadinessOut:
    """Readiness probe: the API can serve traffic. 503 tells the orchestrator to hold traffic."""
    report = service.readiness()
    if not report.ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessOut(
        status="ready" if report.ready else "unavailable",
        version=report.version,
        database="ok" if report.database_ok else "unreachable",
    )
