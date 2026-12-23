from collections.abc import Sequence

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.models import Media, Profile, Project
from app.services.media import MediaRecord, NormalizedImage

_LIBRARY_LIMIT = 200


def _record(row: Media) -> MediaRecord:
    return MediaRecord(
        id=row.id,
        key=row.key,
        url=row.url,
        width=row.width,
        height=row.height,
        size_bytes=row.size_bytes,
        created_at=row.created_at,
    )


class SqlAlchemyMediaRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def find_by_key(self, key: str) -> MediaRecord | None:
        row = self._session.scalar(select(Media).where(Media.key == key))
        return _record(row) if row else None

    def get(self, media_id: int) -> MediaRecord | None:
        row = self._session.get(Media, media_id)
        return _record(row) if row else None

    def list_recent(self) -> Sequence[MediaRecord]:
        rows = self._session.scalars(
            select(Media).order_by(Media.created_at.desc(), Media.id.desc()).limit(_LIBRARY_LIMIT)
        )
        return [_record(row) for row in rows]

    def add(self, key: str, url: str, image: NormalizedImage) -> MediaRecord:
        row = Media(
            key=key, url=url, width=image.width, height=image.height, size_bytes=len(image.data)
        )
        self._session.add(row)
        self._session.flush()
        return _record(row)

    def remove(self, media_id: int) -> None:
        row = self._session.get(Media, media_id)
        if row is not None:
            self._session.delete(row)
            self._session.flush()


class SqlAlchemyMediaUsage:
    """Every column that can point at an uploaded image."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def is_used(self, url: str) -> bool:
        query = select(
            or_(
                exists().where(Profile.avatar_url == url),
                exists().where(Profile.about_image_url == url),
                exists().where(Project.image_url == url),
            )
        )
        return bool(self._session.scalar(query))
