"""File rules. Every lookup is limited to the owner."""
import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.documents import service as documents
from app.files import parsing, storage
from app.files.models import FileText, StoredFile, Task


def _view(file: StoredFile, task: Task) -> dict:
    return {"id": str(file.id), "name": file.name, "kind": file.kind, "size": file.size,
            "created_at": file.created_at.isoformat(), "status": task.status, "error": task.error}


def _rows(user_id: uuid.UUID):
    return select(StoredFile, Task).join(Task, Task.file_id == StoredFile.id).where(
        StoredFile.user_id == user_id)


def _owned(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> tuple[StoredFile, Task]:
    row = db.execute(_rows(user_id).where(StoredFile.id == file_id)).first()
    if not row:  # same answer for "missing" and "someone else's"
        raise ApiError(404, "not_found", "File not found.")
    return row[0], row[1]


def upload(db: Session, user_id: uuid.UUID, filename: str, data: bytes) -> dict:
    name = filename.replace("\\", "/").split("/")[-1]
    name = "".join(c for c in name if c.isprintable()).strip()[-255:]
    kind = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if len(data) > get_settings().max_upload_bytes:
        raise ApiError(413, "file_too_large", "The file is larger than 5 MB.")
    if not data:
        raise ApiError(400, "empty_file", "The file is empty.")
    if kind not in parsing.KINDS or not parsing.check_content(data, kind):
        raise ApiError(415, "unsupported_file", "Upload a real PDF, DOCX, TXT or Markdown file.")
    count = db.scalar(select(func.count()).select_from(StoredFile).where(StoredFile.user_id == user_id))
    if count >= get_settings().max_files_per_user:
        raise ApiError(409, "file_limit", "File limit reached. Delete a file first.")

    duplicate = ApiError(409, "duplicate_file", "You have already uploaded this file.")
    file = StoredFile(id=uuid.uuid4(), user_id=user_id, name=name, kind=kind, size=len(data),
                      sha256=hashlib.sha256(data).hexdigest())
    db.add(file)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise duplicate from None
    task = Task(file_id=file.id)
    db.add(task)
    storage.save(user_id, file.id, data)
    try:
        db.commit()
    except Exception:
        storage.delete(user_id, file.id)
        raise
    return _view(file, task)


def list_files(db: Session, user_id: uuid.UUID, limit: int, offset: int) -> list[dict]:
    query = _rows(user_id).order_by(StoredFile.created_at.desc(), StoredFile.id)
    return [_view(f, t) for f, t in db.execute(query.limit(limit).offset(offset))]


def get_file(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    return _view(*_owned(db, user_id, file_id))


def get_text(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    file, task = _owned(db, user_id, file_id)
    text = db.get(FileText, file.id)
    if task.status != "succeeded" or not text:
        raise ApiError(409, "not_ready", "The text is not ready yet.")
    return {"pages": text.pages}


def retry(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    file, task = _owned(db, user_id, file_id)
    if task.status != "failed":
        raise ApiError(409, "not_failed", "Only a failed file can be retried.")
    task.status, task.attempts, task.error = "queued", 0, None
    db.commit()
    return _view(file, task)


def delete(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> None:
    file, _ = _owned(db, user_id, file_id)
    documents.forget_file(db, file.id)
    db.delete(file)  # text, tasks and search data are removed by the database
    db.commit()
    storage.delete(user_id, file_id)


def export_files(db: Session, user_id: uuid.UUID) -> list[dict]:
    result = []
    for file, task in db.execute(_rows(user_id)):
        text = db.get(FileText, file.id)
        result.append(_view(file, task) | {"pages": text.pages if text else []})
    return result


def remove_user_folder(user_id: uuid.UUID) -> None:
    storage.delete_user_folder(user_id)
