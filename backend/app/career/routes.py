import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import Current, check_origin, current_user
from app.career import schemas, service
from app.core.database import get_session

router = APIRouter(prefix="/api/v1/career", tags=["career"], dependencies=[Depends(check_origin)])


@router.get("/dashboard")
def dashboard(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> dict:
    return service.dashboard(db, current.user.id)


@router.get("/goals")
def list_goals(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> list[dict]:
    return service.list_goals(db, current.user.id)


@router.post("/goals", status_code=201)
def create(body: schemas.GoalIn, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.create_goal(db, current.user.id, body)


@router.get("/goals/{goal_id}")
def get(goal_id: uuid.UUID, current: Current = Depends(current_user),
        db: Session = Depends(get_session)) -> dict:
    return service.view(db, current.user.id, goal_id)


@router.post("/goals/{goal_id}/replan")
def replan(goal_id: uuid.UUID, body: schemas.GoalIn, current: Current = Depends(current_user),
           db: Session = Depends(get_session)) -> dict:
    return service.replan(db, current.user.id, goal_id, body)


@router.post("/goals/{goal_id}/items/{item_id}")
def set_done(goal_id: uuid.UUID, item_id: uuid.UUID, body: schemas.Done,
             current: Current = Depends(current_user), db: Session = Depends(get_session)) -> dict:
    return service.set_done(db, current.user.id, goal_id, item_id, body.done)


@router.delete("/goals/{goal_id}", status_code=204)
def remove(goal_id: uuid.UUID, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.remove(db, current.user.id, goal_id)
