import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.core.database import get_session
from app.resume import schemas, service

router = APIRouter(prefix="/api/v1/resumes", tags=["resumes"], dependencies=[Depends(check_origin)])


@router.post("", status_code=201)
def create(body: schemas.NewResume, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.create(db, current.user.id, body.file_id)


@router.get("")
def list_resumes(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_resumes(db, current.user.id)


@router.get("/versions/{version_id}")
def get_version(version_id: uuid.UUID, current: Current = Depends(current_user),
                db: Session = Depends(get_session)) -> dict:
    return service.view_version(db, current.user.id, version_id)


@router.put("/versions/{version_id}")
def save(version_id: uuid.UUID, body: schemas.ResumeData, current: Current = Depends(current_user),
         db: Session = Depends(get_session)) -> dict:
    return service.save(db, current.user.id, version_id, body)


@router.post("/versions/{version_id}/retry")
def retry(version_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.retry_extraction(db, current.user.id, version_id)


@router.post("/versions/{version_id}/analyse")
def analyse(version_id: uuid.UUID, current: Current = Depends(current_user),
            db: Session = Depends(get_session)) -> dict:
    return service.analyse(db, current.user.id, version_id)


@router.post("/versions/{version_id}/suggest", status_code=202)
def suggest(version_id: uuid.UUID, current: Current = Depends(current_user),
            db: Session = Depends(get_session)) -> dict:
    return service.suggest(db, current.user.id, version_id)


@router.post("/versions/{version_id}/apply", status_code=201)
def apply(version_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.apply(db, current.user.id, version_id)


@router.post("/findings/{finding_id}/decision")
def decide(finding_id: uuid.UUID, body: schemas.Decision, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.decide(db, current.user.id, finding_id, body.decision)


@router.delete("/{resume_id}", status_code=204)
def remove(resume_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.remove(db, current.user.id, resume_id)
