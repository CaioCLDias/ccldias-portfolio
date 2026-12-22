import logging
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.errors import ExternalServiceError, ServiceUnavailableError

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

logger = logging.getLogger(__name__)

# A year: keys are content hashes, so an object never changes behind its URL.
_CACHE_CONTROL = "public, max-age=31536000, immutable"


class StorageUnavailableError(ExternalServiceError):
    code = "storage_unavailable"
    default_message = "The image storage could not save the file. Try again in a moment."


class StorageNotConfiguredError(ServiceUnavailableError):
    code = "storage_not_configured"
    default_message = "Image uploads are not configured on this server."


class R2ObjectStorage:
    """Cloudflare R2 through its S3 API. Objects are public only through the custom domain."""

    def __init__(
        self,
        endpoint_url: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        public_base_url: str,
    ) -> None:
        self._client: S3Client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
            config=Config(retries={"max_attempts": 3, "mode": "standard"}, connect_timeout=5),
        )
        self._bucket = bucket
        self._public_base_url = public_base_url.rstrip("/")

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl=_CACHE_CONTROL,
            )
        except (BotoCoreError, ClientError) as error:
            logger.exception("R2 upload failed for %s", key)
            raise StorageUnavailableError() from error

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError):
            # The row is already gone; an orphan object is harmless and can be swept later.
            logger.exception("R2 delete failed for %s", key)

    def public_url(self, key: str) -> str:
        return f"{self._public_base_url}/{key}"


class DisabledObjectStorage:
    """Used when R2 is not configured (local dev without credentials): uploads fail clearly."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        raise StorageNotConfiguredError()

    def delete(self, key: str) -> None:
        raise StorageNotConfiguredError()

    def public_url(self, key: str) -> str:
        raise StorageNotConfiguredError()
