"""Local file storage for report attachments (S3/MinIO-compatible; authorized access only)."""
import os
import secrets
import uuid
from pathlib import Path

from app.config import get_settings

ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp"}


def upload_dir() -> Path:
    settings = get_settings()
    path = Path(settings.upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_bytes(report_id: int, field_key: str, filename: str, mime: str, data: bytes) -> str:
    """Store file under a non-guessable path; returns the storage_path (never exposed directly)."""
    if mime not in ALLOWED_MIME:
        raise ValueError("Недопустимый тип файла")
    limit = get_settings().max_upload_size_mb * 1024 * 1024
    if len(data) > limit:
        raise ValueError("Файл слишком большой")
    d = upload_dir() / str(report_id)
    d.mkdir(parents=True, exist_ok=True)
    salt = secrets.token_hex(6)
    suffix = Path(filename).suffix or ".png"
    storage_path = d / f"{uu_id(field_key)}_{salt}{suffix}"
    storage_path.write_bytes(data)
    os.chmod(storage_path, 0o600)
    return str(storage_path)


def uu_id(field_key: str) -> str:
    return f"{field_key}_{uuid.uuid4().hex[:8]}"
