from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from app.services.media import (
    MediaDependencies,
    MediaRecord,
    NormalizedImage,
    UnsupportedImageError,
)
from tests.fakes.admin import FakeTransaction

PUBLIC_BASE = "https://cdn.example.test"


class FakeNormalizer:
    """Accepts anything that starts with b"img" and echoes it back as the "WebP"."""

    def normalize(self, data: bytes, max_width: int) -> NormalizedImage:
        if not data.startswith(b"img"):
            raise UnsupportedImageError()
        return NormalizedImage(data=b"webp:" + data, width=min(800, max_width), height=600)


@dataclass
class FakeStorage:
    objects: dict[str, bytes] = field(default_factory=dict)
    deleted: list[str] = field(default_factory=list)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data

    def delete(self, key: str) -> None:
        self.objects.pop(key, None)
        self.deleted.append(key)

    def public_url(self, key: str) -> str:
        return f"{PUBLIC_BASE}/{key}"


@dataclass
class FakeMediaRepository:
    rows: list[MediaRecord] = field(default_factory=list)

    def find_by_key(self, key: str) -> MediaRecord | None:
        return next((r for r in self.rows if r.key == key), None)

    def get(self, media_id: int) -> MediaRecord | None:
        return next((r for r in self.rows if r.id == media_id), None)

    def list_recent(self) -> Sequence[MediaRecord]:
        return list(reversed(self.rows))

    def add(self, key: str, url: str, image: NormalizedImage) -> MediaRecord:
        record = MediaRecord(
            id=len(self.rows) + 1,
            key=key,
            url=url,
            width=image.width,
            height=image.height,
            size_bytes=len(image.data),
            created_at=datetime(2026, 12, 22, tzinfo=UTC),
        )
        self.rows.append(replace(record))
        return record

    def remove(self, media_id: int) -> None:
        self.rows = [r for r in self.rows if r.id != media_id]


@dataclass
class FakeUsage:
    used_urls: set[str] = field(default_factory=set)

    def is_used(self, url: str) -> bool:
        return url in self.used_urls


@dataclass
class MediaWorld:
    storage: FakeStorage = field(default_factory=FakeStorage)
    repository: FakeMediaRepository = field(default_factory=FakeMediaRepository)
    usage: FakeUsage = field(default_factory=FakeUsage)
    transaction: FakeTransaction = field(default_factory=FakeTransaction)

    def deps(self) -> MediaDependencies:
        return MediaDependencies(
            normalizer=FakeNormalizer(),
            storage=self.storage,
            repository=self.repository,
            usage=self.usage,
            transaction=self.transaction,
        )
