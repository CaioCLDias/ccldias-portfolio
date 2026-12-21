from dataclasses import dataclass
from typing import Protocol


class DatabaseProbe(Protocol):
    def is_reachable(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class LivenessReport:
    version: str


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    version: str
    database_ok: bool

    @property
    def ready(self) -> bool:
        return self.database_ok


class HealthService:
    """Answers liveness and readiness questions about the running application."""

    def __init__(self, *, version: str, database: DatabaseProbe) -> None:
        self._version = version
        self._database = database

    def liveness(self) -> LivenessReport:
        return LivenessReport(version=self._version)

    def readiness(self) -> ReadinessReport:
        return ReadinessReport(version=self._version, database_ok=self._database.is_reachable())
