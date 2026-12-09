"""Private Neon Object Storage adapter for clinical images."""

import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
from botocore.config import Config


class ImageStorageError(RuntimeError):
    """Storage configuration or object operation failed."""


class NeonImageStorage:
    def __init__(self) -> None:
        required = (
            "AWS_ENDPOINT_URL_S3",
            "AWS_REGION",
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
        )
        if any(not os.getenv(name) for name in required):
            raise ImageStorageError(
                "Neon image storage is missing required environment variables."
            )

        self.bucket = os.getenv("IMAGE_STORAGE_BUCKET", "images")
        self.url_ttl_seconds = int(os.getenv("IMAGE_URL_TTL_SECONDS", "900"))
        self.client = boto3.client(
            "s3",
            endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],
            region_name=os.environ["AWS_REGION"],
            aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
            config=Config(s3={"addressing_style": "path"}),
        )

    def upload(self, key: str, content: bytes, content_type: str) -> None:
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
                CacheControl="private, no-store",
            )
        except Exception as exc:
            raise ImageStorageError("Unable to store clinical image.") from exc

    def delete(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            raise ImageStorageError("Unable to remove incomplete image upload.") from exc

    def create_read_url(self, key: str) -> tuple[str, datetime]:
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self.url_ttl_seconds
        )
        try:
            url = self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=self.url_ttl_seconds,
            )
        except Exception as exc:
            raise ImageStorageError("Unable to create clinical image URL.") from exc
        return url, expires_at

    def download_to_path(self, key: str, destination: Path) -> Path:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("wb") as output:
                shutil.copyfileobj(response["Body"], output)
        except Exception as exc:
            raise ImageStorageError("Unable to download clinical image.") from exc
        return destination