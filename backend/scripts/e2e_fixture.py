"""Prepares a disposable *_test database for the frontend end-to-end tests.

Resets the schema with the real migrations, seeds the legacy content and creates one admin.
Prints the admin's TOTP secret as JSON so the tests can generate codes. Refuses any database
whose name does not end in "_test".

    DATABASE_URL=...portfolio_test E2E_ADMIN_PASSWORD=... uv run python -m scripts.e2e_fixture
"""

import json
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from alembic.config import Config
from sqlalchemy import make_url

from alembic import command
from app.api.deps import build_admin_account_service
from app.cli import main as cli_main
from app.core.config import get_settings
from app.core.database import get_session_factory

BACKEND_DIR = Path(__file__).resolve().parents[1]
ADMIN_EMAIL = "e2e-admin@example.com"


def main() -> int:
    settings = get_settings()
    database = make_url(settings.database_url).database or ""
    if not database.endswith("_test"):
        print(f"Refusing to reset '{database}': use a *_test database.", file=sys.stderr)
        return 1

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    if cli_main(["seed", "--email", "contact@example.com"]) != 0:
        return 1
    with get_session_factory()() as session:
        created = build_admin_account_service(session, settings).create_admin(
            ADMIN_EMAIL, os.environ["E2E_ADMIN_PASSWORD"]
        )
    secret = parse_qs(urlparse(created.totp_provisioning_uri).query)["secret"][0]
    print(json.dumps({"email": ADMIN_EMAIL, "totp_secret": secret}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
