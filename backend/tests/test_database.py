import os

import pytest
from sqlalchemy import create_engine

from app.core.database import SqlAlchemyDatabaseProbe, get_engine


def test_probe_reports_unreachable_database() -> None:
    engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 1},
    )

    assert SqlAlchemyDatabaseProbe(engine).is_reachable() is False


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1", reason="set RUN_DB_TESTS=1 with a running PostgreSQL"
)
def test_probe_reports_real_database_reachable() -> None:
    get_engine.cache_clear()

    assert SqlAlchemyDatabaseProbe(get_engine()).is_reachable() is True
