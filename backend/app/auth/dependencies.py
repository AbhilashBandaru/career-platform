"""Guards that routes use to require a signed-in user."""
import secrets
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.models import User, UserSession
from app.core.config import get_settings
from app.core.database import get_session
from app.core.errors import ApiError

COOKIE = "session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def check_origin(request: Request) -> None:
    """Browsers send Origin with changes. Another website's Origin is refused."""
    origin = request.headers.get("origin")
    if request.method not in SAFE_METHODS and origin and origin not in get_settings().allowed_origins:
        raise ApiError(403, "bad_origin", "This request came from another site.")


@dataclass
class Current:
    user: User
    session: UserSession


def current_user(request: Request, db: Session = Depends(get_session)) -> Current:
    session, user = service.authenticate(db, request.cookies.get(COOKIE))
    if request.method not in SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent.encode(), session.csrf_token.encode()):
            raise ApiError(403, "bad_csrf_token", "Reload the page and try again.")
    return Current(user=user, session=session)
