import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.core.database import get_session
from app.documents import schemas, service

router = APIRouter(prefix="/api/v1/collections", tags=["documents"], dependencies=[Depends(check_origin)])


@router.get("")
def list_collections(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_collections(db, current.user.id)


@router.post("", status_code=201)
def create(body: schemas.NewCollection, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.create_collection(db, current.user.id, body.name)


@router.get("/{collection_id}")
def get(collection_id: uuid.UUID, current: Current = Depends(current_user),
        db: Session = Depends(get_session)) -> dict:
    return service.view(db, current.user.id, collection_id)


@router.delete("/{collection_id}", status_code=204)
def delete(collection_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.delete_collection(db, current.user.id, collection_id)


@router.post("/{collection_id}/documents", status_code=201)
def add_document(collection_id: uuid.UUID, body: schemas.NewDocument,
                 current: Current = Depends(current_user), db: Session = Depends(get_session)) -> dict:
    return service.add_document(db, current.user.id, collection_id, body.file_id)


@router.post("/{collection_id}/documents/{document_id}/retry")
def retry(collection_id: uuid.UUID, document_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.retry_document(db, current.user.id, collection_id, document_id)


@router.delete("/{collection_id}/documents/{document_id}", status_code=204)
def remove_document(collection_id: uuid.UUID, document_id: uuid.UUID,
                    current: Current = Depends(current_user), db: Session = Depends(get_session)):
    service.remove_document(db, current.user.id, collection_id, document_id)


@router.post("/{collection_id}/questions", status_code=202)
def ask(collection_id: uuid.UUID, body: schemas.Question, current: Current = Depends(current_user),
        db: Session = Depends(get_session)) -> dict:
    return service.ask(db, current.user.id, collection_id, body.question)
