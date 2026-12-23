"""Files on disk. Names are random IDs; the user's file name is never used as a path."""
import shutil
import uuid
from pathlib import Path

from app.core.config import get_settings


def path_for(user_id: uuid.UUID, file_id: uuid.UUID) -> Path:
    return get_settings().upload_dir / str(user_id) / str(file_id)


def save(user_id: uuid.UUID, file_id: uuid.UUID, data: bytes) -> None:
    path = path_for(user_id, file_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def delete(user_id: uuid.UUID, file_id: uuid.UUID) -> None:
    path_for(user_id, file_id).unlink(missing_ok=True)


def delete_user_folder(user_id: uuid.UUID) -> None:
    shutil.rmtree(get_settings().upload_dir / str(user_id), ignore_errors=True)
