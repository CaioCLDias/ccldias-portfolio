"""Operational commands.

uv run python -m app.cli create-admin --email you@example.com
uv run python -m app.cli seed --email contact@example.com [--translate]
uv run python -m app.cli purge-chat-questions [--days 90]
"""

import argparse
import getpass
import io
import json
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import qrcode

from app.api.deps import build_admin_account_service, get_translator
from app.api.v1.admin.content import RESOURCES
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.errors import DomainError
from app.repositories.chat import SqlAlchemyQuestionLog
from app.repositories.content import SqlAlchemyContentRepository
from app.repositories.translations import SqlAlchemyTranslationStore
from app.services.admin_accounts import AdminAccountService, CreatedAdmin
from app.services.legacy_import import (
    ProfileSeed,
    SeedItem,
    education_items,
    experience_items,
    profile_item,
    project_items,
)
from app.services.seed import SeedService, SeedTarget
from app.services.translation import TranslationService

DEFAULT_LEGACY_DIR = Path(__file__).resolve().parents[1] / "seed" / "legacy"

PasswordPrompt = Callable[[str], str]


def ascii_qr(data: str) -> str:
    qr = qrcode.QRCode(border=1)
    qr.add_data(data)
    out = io.StringIO()
    qr.print_ascii(out=out, invert=True)
    return out.getvalue()


def read_new_password(prompt: PasswordPrompt) -> str:
    password = prompt("Password: ")
    if password != prompt("Repeat password: "):
        raise SystemExit("Passwords do not match.")
    return password


def create_admin(service: AdminAccountService, email: str, prompt: PasswordPrompt) -> CreatedAdmin:
    created = service.create_admin(email, read_new_password(prompt))
    print(f"Admin {created.email} created.")
    print("Scan this QR code with your authenticator app. It is shown only once:\n")
    print(ascii_qr(created.totp_provisioning_uri))
    return created


def load_legacy_items(directory: Path, profile: ProfileSeed) -> list[SeedItem]:
    def read(name: str) -> Any:
        return json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))

    return [
        profile_item(read("about"), profile),
        *experience_items(read("professional")),
        *project_items(read("projects")),
        *education_items(read("academic")),
    ]


def seed(args: argparse.Namespace) -> None:
    profile = ProfileSeed(
        full_name=args.full_name,
        email=args.email,
        headline=args.headline,
        github_url=args.github,
        linkedin_url=args.linkedin,
    )
    items = load_legacy_items(Path(args.source), profile)
    with get_session_factory()() as session:
        targets = {
            r.entity_type: SeedTarget(
                SqlAlchemyContentRepository(session, r.model, *r.order_by()),
                r.model,
                r.fields.validated,
            )
            for r in RESOURCES
        }
        store = SqlAlchemyTranslationStore(session)
        jobs = SeedService(targets, store, session).seed(items)
        print(f"Seeded {len(items)} items in Portuguese.")
        if args.translate:
            translator = TranslationService(store, get_translator(), session)
            for job in jobs:
                translator.run(job)
            print(f"Requested English translations for {len(jobs)} items.")


def purge_chat_questions(log: SqlAlchemyQuestionLog, days: int) -> int:
    if days < 1:
        raise SystemExit("--days must be at least 1.")
    removed = log.purge_before(datetime.now(UTC) - timedelta(days=days))
    print(f"Deleted {removed} chat questions older than {days} days.")
    return removed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-admin", help="Create an admin user with TOTP")
    create.add_argument("--email", required=True)
    seeder = commands.add_parser("seed", help="Import the old static-site JSON as Portuguese")
    seeder.add_argument("--email", required=True, help="Public contact e-mail for the profile")
    seeder.add_argument("--full-name", default="Caio Dias")
    seeder.add_argument("--headline", default="Engenheiro de Software Backend")
    seeder.add_argument("--github", default="https://github.com/CaioCLDias")
    seeder.add_argument(
        "--linkedin", default="https://www.linkedin.com/in/caio-cesar-lorenzon-dias/"
    )
    seeder.add_argument("--source", default=str(DEFAULT_LEGACY_DIR))
    seeder.add_argument("--translate", action="store_true", help="Also machine-translate to en")
    purge = commands.add_parser("purge-chat-questions", help="Delete old chat questions")
    purge.add_argument("--days", type=int, default=90, help="Keep this many days (default 90)")
    args = parser.parse_args(argv)

    try:
        if args.command == "create-admin":
            with get_session_factory()() as session:
                service = build_admin_account_service(session, get_settings())
                create_admin(service, args.email, getpass.getpass)
        elif args.command == "purge-chat-questions":
            purge_chat_questions(SqlAlchemyQuestionLog(get_session_factory()), args.days)
        else:
            seed(args)
    except DomainError as error:
        print(f"Error: {error.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
