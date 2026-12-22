"""Admin image uploads: checked, re-encoded as WebP without metadata, stored by content hash."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.core.errors import BusinessRuleViolationError, ConflictError, NotFoundError
from app.services.ports import Transaction

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMAGE_WIDTH = 1600
WEBP_CONTENT_TYPE = "image/webp"


class MediaTooLargeError(BusinessRuleViolationError):
    code = "media_too_large"
    default_message = "The image is larger than 5 MB."


class UnsupportedImageError(BusinessRuleViolationError):
    code = "unsupported_image"
    default_message = "The file is not a JPEG, PNG or WebP image."


class MediaNotFoundError(NotFoundError):
    code = "media_not_found"
    default_message = "The image was not found."


class MediaInUseError(ConflictError):
    code = "media_in_use"
    default_message = "The image is still used by the site; replace it there before deleting it."


@dataclass(frozen=True, slots=True)
class NormalizedImage:
    data: bytes
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class MediaRecord:
    id: int
    key: str
    url: str
    width: int
    height: int
    size_bytes: int
    created_at: datetime


class ImageNormalizer(Protocol):
    def normalize(self, data: bytes, max_width: int) -> NormalizedImage:
        """Re-encode as WebP without metadata; raises UnsupportedImageError for anything else."""
        ...


class ObjectStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def delete(self, key: str) -> None: ...
    def public_url(self, key: str) -> str: ...


class MediaRepository(Protocol):
    def find_by_key(self, key: str) -> MediaRecord | None: ...
    def get(self, media_id: int) -> MediaRecord | None: ...
    def list_recent(self) -> Sequence[MediaRecord]: ...
    def add(self, key: str, url: str, image: NormalizedImage) -> MediaRecord: ...
    def remove(self, media_id: int) -> None: ...


class MediaUsage(Protocol):
    def is_used(self, url: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class MediaDependencies:
    normalizer: ImageNormalizer
    storage: ObjectStorage
    repository: MediaRepository
    usage: MediaUsage
    transaction: Transaction


def content_key(image: NormalizedImage) -> str:
    """Same bytes, same key: a repeat upload is a no-op and the URL can be cached forever."""
    return f"images/{hashlib.sha256(image.data).hexdigest()[:32]}.webp"


class MediaService:
    def __init__(self, deps: MediaDependencies) -> None:
        self._deps = deps

    def upload(self, data: bytes) -> MediaRecord:
        if len(data) > MAX_UPLOAD_BYTES:
            raise MediaTooLargeError(details={"max_bytes": MAX_UPLOAD_BYTES})
        image = self._deps.normalizer.normalize(data, MAX_IMAGE_WIDTH)
        key = content_key(image)
        existing = self._deps.repository.find_by_key(key)
        if existing is not None:
            return existing
        self._deps.storage.put(key, image.data, WEBP_CONTENT_TYPE)
        record = self._deps.repository.add(key, self._deps.storage.public_url(key), image)
        self._deps.transaction.commit()
        return record

    def list_recent(self) -> Sequence[MediaRecord]:
        return self._deps.repository.list_recent()

    def delete(self, media_id: int) -> None:
        record = self._deps.repository.get(media_id)
        if record is None:
            raise MediaNotFoundError(details={"id": media_id})
        if self._deps.usage.is_used(record.url):
            raise MediaInUseError(details={"id": media_id})
        self._deps.repository.remove(media_id)
        self._deps.transaction.commit()
        self._deps.storage.delete(record.key)
