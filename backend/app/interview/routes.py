import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.core.database import get_session
from app.interview import schemas, service

router = APIRouter(prefix="/api/v1/interviews", tags=["interviews"], dependencies=[Depends(check_origin)])


@router.post("", status_code=201)
def create(body: schemas.NewSession, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.create(db, current.user.id, body)


@router.get("")
def list_sessions(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_sessions(db, current.user.id)


@router.get("/{session_id}")
def get(session_id: uuid.UUID, current: Current = Depends(current_user),
        db: Session = Depends(get_session)) -> dict:
    return service.view(db, current.user.id, session_id)


@router.post("/{session_id}/questions/{question_id}/answer", status_code=202)
def answer(session_id: uuid.UUID, question_id: uuid.UUID, body: schemas.AnswerIn,
           current: Current = Depends(current_user), db: Session = Depends(get_session)) -> dict:
    return service.answer(db, current.user.id, session_id, question_id, body.answer)


@router.post("/{session_id}/retry")
def retry(session_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.retry(db, current.user.id, session_id)


@router.post("/{session_id}/finish")
def finish(session_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.finish(db, current.user.id, session_id)


@router.delete("/{session_id}", status_code=204)
def remove(session_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.remove(db, current.user.id, session_id)
