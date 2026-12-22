from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AdminSession, AdminUser, AuditLog


class AdminUserStore(Protocol):
    def get(self, user_id: int) -> AdminUser | None: ...
    def get_by_email(self, email: str) -> AdminUser | None: ...
    def add(self, user: AdminUser) -> None: ...


class AdminSessionStore(Protocol):
    def add(self, session: AdminSession) -> None: ...
    def get_by_token_hash(self, token_hash: str) -> AdminSession | None: ...
    def delete(self, session_id: int) -> None: ...


class AuditTrail(Protocol):
    def record(self, entry: AuditLog) -> None: ...


class SqlAlchemyAdminUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: int) -> AdminUser | None:
        return self._session.get(AdminUser, user_id)

    def get_by_email(self, email: str) -> AdminUser | None:
        return self._session.scalars(select(AdminUser).where(AdminUser.email == email)).first()

    def add(self, user: AdminUser) -> None:
        self._session.add(user)
        self._session.flush()


class SqlAlchemyAdminSessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, session: AdminSession) -> None:
        self._session.add(session)
        self._session.flush()

    def get_by_token_hash(self, token_hash: str) -> AdminSession | None:
        query = select(AdminSession).where(AdminSession.token_hash == token_hash)
        return self._session.scalars(query).first()

    def delete(self, session_id: int) -> None:
        self._session.execute(delete(AdminSession).where(AdminSession.id == session_id))


class SqlAlchemyAuditTrail:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record(self, entry: AuditLog) -> None:
        self._session.add(entry)
