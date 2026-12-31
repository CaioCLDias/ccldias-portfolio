from collections.abc import Sequence
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolationError, ConflictError
from app.models import Base, Project


class DuplicateContentError(ConflictError):
    code = "duplicate_content"
    default_message = "Another item already uses one of these unique values."


class MissingReferenceError(BusinessRuleViolationError):
    code = "missing_reference"
    default_message = "The item refers to another item that does not exist."


FOREIGN_KEY_VIOLATION = "23503"


class ContentReader[T](Protocol):
    def list_all(self) -> Sequence[T]: ...


class ProjectReader(ContentReader[Project], Protocol):
    def get_by_slug(self, slug: str) -> Project | None: ...


class ContentStore[T](ContentReader[T], Protocol):
    def get(self, entity_id: int) -> T | None: ...
    def add(self, entity: T) -> None: ...
    def save(self, entity: T) -> None: ...
    def delete(self, entity: T) -> None: ...


class SqlAlchemyContentRepository[M: Base]:
    """Generic access to one content model, listed in a fixed display order."""

    def __init__(self, session: Session, model: type[M], *order_by: Any) -> None:
        self._session = session
        self._model = model
        self._order_by = order_by

    def list_all(self) -> Sequence[M]:
        return self._session.scalars(select(self._model).order_by(*self._order_by)).all()

    def get(self, entity_id: int) -> M | None:
        return self._session.get(self._model, entity_id)

    def add(self, entity: M) -> None:
        self._session.add(entity)
        self._flush()

    def save(self, entity: M) -> None:
        self._flush()

    def delete(self, entity: M) -> None:
        self._session.delete(entity)
        self._flush()

    def _flush(self) -> None:
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            if getattr(exc.orig, "sqlstate", None) == FOREIGN_KEY_VIOLATION:
                raise MissingReferenceError() from exc
            raise DuplicateContentError() from exc


class SqlAlchemyProjectRepository(SqlAlchemyContentRepository[Project]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Project, Project.sort_order, Project.id)

    def get_by_slug(self, slug: str) -> Project | None:
        return self._session.scalars(select(Project).where(Project.slug == slug)).first()
