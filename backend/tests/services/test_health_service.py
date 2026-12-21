from app.services.health import HealthService
from tests.conftest import FakeDatabaseProbe


def test_liveness_reports_version_without_touching_database() -> None:
    probe = FakeDatabaseProbe(reachable=False)

    report = HealthService(version="2.0.0", database=probe).liveness()

    assert report.version == "2.0.0"


def test_readiness_is_ready_when_database_is_reachable() -> None:
    report = HealthService(version="2.0.0", database=FakeDatabaseProbe(True)).readiness()

    assert report.ready is True
    assert report.database_ok is True


def test_readiness_is_not_ready_when_database_is_down() -> None:
    report = HealthService(version="2.0.0", database=FakeDatabaseProbe(False)).readiness()

    assert report.ready is False
    assert report.database_ok is False
