import uuid

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.core.config import get_settings
from app.core.database import get_session
from app.core.errors import _error
from app.files import service

PREFIX = "/api/v1/files"
router = APIRouter(prefix=PREFIX, tags=["files"], dependencies=[Depends(check_origin)])


async def limit_upload_size(request: Request, call_next):
    """Refuse a huge upload before it is read. 64 KB allows for the form wrapper."""
    if request.method == "POST" and request.url.path == PREFIX:
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return _error(request, 411, "length_required", "The upload size is missing.")
        if int(length) > get_settings().max_upload_bytes + 64 * 1024:
            return _error(request, 413, "file_too_large", "The file is larger than 5 MB.")
    return await call_next(request)


@router.post("", status_code=201)
def upload(file: UploadFile = File(), current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    data = file.file.read(get_settings().max_upload_bytes + 1)
    return service.upload(db, current.user.id, file.filename or "", data)


@router.get("")
def list_files(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
               current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_files(db, current.user.id, limit, offset)


@router.get("/{file_id}")
def get_file(file_id: uuid.UUID, current: Current = Depends(current_user),
             db: Session = Depends(get_session)) -> dict:
    return service.get_file(db, current.user.id, file_id)


@router.get("/{file_id}/text")
def get_text(file_id: uuid.UUID, current: Current = Depends(current_user),
             db: Session = Depends(get_session)) -> dict:
    return service.get_text(db, current.user.id, file_id)


@router.post("/{file_id}/retry")
def retry(file_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.retry(db, current.user.id, file_id)


@router.delete("/{file_id}", status_code=204)
def delete(file_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.delete(db, current.user.id, file_id)
