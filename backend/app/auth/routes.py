from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth import schemas, service
from app.auth.dependencies import COOKIE, Current, check_origin, current_user
from app.auth.models import User, UserSession
from app.core.config import get_settings
from app.core.database import get_session

router = APIRouter(prefix="/api/v1/auth", tags=["auth"], dependencies=[Depends(check_origin)])


def _account(user: User) -> schemas.Account:
    return schemas.Account(email=user.email, created_at=user.created_at)


def _signed_in(response: Response, user: User, token: str, session: UserSession) -> schemas.SignedIn:
    settings = get_settings()
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="strict", secure=settings.cookie_secure,
        max_age=settings.session_days * 86400, path="/",
    )
    return schemas.SignedIn(user=_account(user), csrf_token=session.csrf_token)


@router.post("/register", response_model=schemas.SignedIn, status_code=201)
def register(body: schemas.Register, response: Response, db: Session = Depends(get_session)):
    return _signed_in(response, *service.register(db, body.email, body.password))


@router.post("/login", response_model=schemas.SignedIn)
def login(body: schemas.Login, response: Response, db: Session = Depends(get_session)):
    return _signed_in(response, *service.login(db, body.email, body.password))


@router.get("/me", response_model=schemas.SignedIn)
def me(current: Current = Depends(current_user)):
    return schemas.SignedIn(user=_account(current.user), csrf_token=current.session.csrf_token)


@router.post("/logout", status_code=204)
def logout(response: Response, current: Current = Depends(current_user),
           db: Session = Depends(get_session)):
    service.logout(db, current.session)
    response.delete_cookie(COOKIE, path="/")


@router.post("/password", status_code=204)
def change_password(body: schemas.ChangePassword, current: Current = Depends(current_user),
                    db: Session = Depends(get_session)):
    service.change_password(db, current.user, current.session,
                            body.current_password, body.new_password)


@router.get("/export")
def export(current: Current = Depends(current_user), db: Session = Depends(get_session)) -> dict:
    return service.export_data(db, current.user)


@router.delete("/me", status_code=204)
def delete_account(body: schemas.DeleteAccount, response: Response,
                   current: Current = Depends(current_user), db: Session = Depends(get_session)):
    service.delete_account(db, current.user, body.password)
    response.delete_cookie(COOKIE, path="/")
