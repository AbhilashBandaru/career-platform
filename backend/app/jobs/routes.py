import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.core.database import get_session
from app.jobs import schemas, service

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"], dependencies=[Depends(check_origin)])


@router.post("", status_code=201)
def create(body: schemas.NewJob, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.create(db, current.user.id, body)


@router.get("")
def list_jobs(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_jobs(db, current.user.id)


@router.get("/{job_id}")
def get_job(job_id: uuid.UUID, current: Current = Depends(current_user),
            db: Session = Depends(get_session)) -> dict:
    return service.view(db, current.user.id, job_id)


@router.put("/{job_id}")
def save(job_id: uuid.UUID, body: schemas.JobData, current: Current = Depends(current_user),
         db: Session = Depends(get_session)) -> dict:
    return service.save(db, current.user.id, job_id, body)


@router.post("/{job_id}/retry")
def retry(job_id: uuid.UUID, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.retry(db, current.user.id, job_id)


@router.post("/{job_id}/status")
def set_status(job_id: uuid.UUID, body: schemas.Status, current: Current = Depends(current_user),
               db: Session = Depends(get_session)) -> dict:
    return service.set_status(db, current.user.id, job_id, body.status)


@router.post("/{job_id}/match")
def match(job_id: uuid.UUID, body: schemas.MatchRequest, current: Current = Depends(current_user),
          db: Session = Depends(get_session)) -> dict:
    return service.match(db, current.user.id, job_id, body.version_id, body.years)


@router.delete("/{job_id}", status_code=204)
def remove(job_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.remove(db, current.user.id, job_id)
