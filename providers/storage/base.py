from __future__ import annotations

from pathlib import Path
from typing import Protocol


class StorageProvider(Protocol):
    """Abstract interface for object storage providers.

    Concrete implementations must provide multipart upload with retries,
    and presigned URL generation to allow ASR providers to pull the file.
    """

    def put(self, local_path: Path, key: str, content_type: str | None = None) -> str:
        """Upload a local file to the bucket with the given key.

        Returns the object key (or full object path) for later reference.
        """

    def get_presigned_url(self, key: str, expires_in_seconds: int = 24 * 3600) -> str:
        """Generate a time-limited signed HTTPS URL for public download."""

    def head(self, key: str) -> dict:
        """Return object metadata such as ETag and Content-Length."""

    def exists(self, key: str) -> bool:
        """Return True if the object exists."""


