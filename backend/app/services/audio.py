"""Where narration files live. Recording happens only in scripts/generate_audio.py, never in a web request."""
from pathlib import Path
from typing import Protocol

from ..config import get_settings


class AudioStore(Protocol):
    def save(self, name: str, data: bytes, content_type: str) -> str:
        """Store one file and return the URL the browser should play."""
        ...


class LocalAudioStore:
    """A folder on disk, served by the API at /media/audio."""

    def __init__(self, folder: str):
        self.folder = Path(folder)

    def save(self, name: str, data: bytes, content_type: str) -> str:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(data)
        return f"/media/audio/{name}"


class AzureAudioStore:
    """Azure Blob Storage. The container must allow public read of blobs, because browsers play the URL directly.
    For AWS, write the same class over S3."""

    def __init__(self, connection_string: str, container: str, service=None):
        if service is None:
            from azure.storage.blob import BlobServiceClient
            service = BlobServiceClient.from_connection_string(connection_string)
        self.container = service.get_container_client(container)

    def save(self, name: str, data: bytes, content_type: str) -> str:
        from azure.storage.blob import ContentSettings
        blob = self.container.upload_blob(name, data, overwrite=True, content_settings=ContentSettings(
            content_type=content_type, cache_control="public, max-age=31536000, immutable"))
        return blob.url


def audio_store() -> AudioStore:
    s = get_settings()
    if s.azure_storage_connection_string:
        return AzureAudioStore(s.azure_storage_connection_string, s.azure_storage_container)
    return LocalAudioStore(s.audio_dir)
