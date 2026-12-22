import pytest

from app.services.media import (
    MAX_UPLOAD_BYTES,
    MediaInUseError,
    MediaNotFoundError,
    MediaService,
    MediaTooLargeError,
    UnsupportedImageError,
)
from tests.fakes.media import PUBLIC_BASE, MediaWorld


@pytest.fixture
def world() -> MediaWorld:
    return MediaWorld()


@pytest.fixture
def service(world: MediaWorld) -> MediaService:
    return MediaService(world.deps())


def test_upload_stores_the_normalised_image_under_its_content_hash(
    service: MediaService, world: MediaWorld
) -> None:
    record = service.upload(b"img-photo")

    assert record.key.startswith("images/") and record.key.endswith(".webp")
    assert world.storage.objects[record.key] == b"webp:img-photo"
    assert record.url == f"{PUBLIC_BASE}/{record.key}"
    assert world.transaction.commits == 1


def test_uploading_the_same_image_twice_reuses_the_first_one(
    service: MediaService, world: MediaWorld
) -> None:
    first = service.upload(b"img-photo")
    second = service.upload(b"img-photo")

    assert second == first
    assert len(world.repository.rows) == 1
    assert world.transaction.commits == 1


def test_an_upload_over_the_limit_is_refused_before_decoding(
    service: MediaService, world: MediaWorld
) -> None:
    with pytest.raises(MediaTooLargeError):
        service.upload(b"img" + b"x" * MAX_UPLOAD_BYTES)

    assert not world.storage.objects


def test_a_file_that_is_not_an_image_is_refused(service: MediaService, world: MediaWorld) -> None:
    with pytest.raises(UnsupportedImageError):
        service.upload(b"%PDF-1.7")

    assert not world.storage.objects
    assert not world.repository.rows


def test_delete_removes_the_row_then_the_object(service: MediaService, world: MediaWorld) -> None:
    record = service.upload(b"img-photo")

    service.delete(record.id)

    assert not world.repository.rows
    assert world.storage.deleted == [record.key]


def test_an_image_in_use_cannot_be_deleted(service: MediaService, world: MediaWorld) -> None:
    record = service.upload(b"img-photo")
    world.usage.used_urls.add(record.url)

    with pytest.raises(MediaInUseError):
        service.delete(record.id)

    assert world.repository.rows
    assert not world.storage.deleted


def test_deleting_an_unknown_image_is_not_found(service: MediaService) -> None:
    with pytest.raises(MediaNotFoundError):
        service.delete(99)
