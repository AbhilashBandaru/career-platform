"""Account rules. No HTTP details here."""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import repository, security
from app.auth.models import User, UserSession
from app.core.config import get_settings
from app.career import service as career
from app.core.errors import ApiError
from app.documents import service as documents
from app.files import service as files
from app.interview import service as interviews
from app.jobs import service as jobs
from app.resume import service as resume


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _start_session(db: Session, user: User) -> tuple[str, UserSession]:
    token = secrets.token_urlsafe(32)
    session = UserSession(
        user_id=user.id, token_hash=security.hash_token(token),
        csrf_token=secrets.token_urlsafe(32),
        expires_at=_now() + timedelta(days=get_settings().session_days),
    )
    db.add(session)
    return token, session


def _limit(key: str) -> None:
    if not security.password_attempts.try_acquire(key):
        raise ApiError(429, "too_many_attempts", "Too many attempts. Try again in 15 minutes.")


def _confirm_password(user: User, password: str) -> None:
    key = f"confirm:{user.id}"
    _limit(key)
    if not security.verify_password(user.password_hash, password):
        raise ApiError(403, "wrong_password", "The password is not correct.")
    security.password_attempts.reset(key)


def register(db: Session, email: str, password: str) -> tuple[User, str, UserSession]:
    taken = ApiError(409, "email_taken", "An account with this email already exists.")
    email = email.lower()
    if repository.find_user_by_email(db, email):
        raise taken
    user = User(email=email, password_hash=security.hash_password(password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # two requests registered the same email at once
        db.rollback()
        raise taken from None
    token, session = _start_session(db, user)
    repository.record(db, user.id, "registered")
    db.commit()
    return user, token, session


def login(db: Session, email: str, password: str) -> tuple[User, str, UserSession]:
    email = email.lower()
    key = f"login:{email}"
    _limit(key)
    user = repository.find_user_by_email(db, email)
    valid = security.verify_password(user.password_hash if user else security.DUMMY_HASH, password)
    if not user or not valid:
        # The same answer for both, so it does not reveal which emails exist.
        raise ApiError(401, "bad_credentials", "Email or password is not correct.")
    security.password_attempts.reset(key)
    repository.delete_expired_sessions(db, user.id, _now())
    token, session = _start_session(db, user)
    repository.record(db, user.id, "logged_in")
    db.commit()
    return user, token, session


def authenticate(db: Session, token: str | None) -> tuple[UserSession, User]:
    found = repository.find_session(db, security.hash_token(token), _now()) if token else None
    if not found:
        raise ApiError(401, "not_signed_in", "Please sign in.")
    return found


def logout(db: Session, session: UserSession) -> None:
    session.revoked_at = _now()
    repository.record(db, session.user_id, "logged_out")
    db.commit()


def change_password(db: Session, user: User, session: UserSession, current: str, new: str) -> None:
    _confirm_password(user, current)
    user.password_hash = security.hash_password(new)
    repository.revoke_sessions(db, user.id, _now(), keep=session.id)
    repository.record(db, user.id, "password_changed")
    db.commit()


def export_data(db: Session, user: User) -> dict:
    """Everything stored about this user, without password or token hashes."""
    return {
        "account": {"email": user.email, "created_at": user.created_at.isoformat()},
        "sessions": [
            {"created_at": s.created_at.isoformat(), "expires_at": s.expires_at.isoformat(),
             "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None}
            for s in repository.list_sessions(db, user.id)
        ],
        "files": files.export_files(db, user.id),
        "resumes": resume.export_resumes(db, user.id),
        "jobs": jobs.export_jobs(db, user.id),
        "collections": documents.export_documents(db, user.id),
        "interviews": interviews.export_sessions(db, user.id),
        "goals": career.export_goals(db, user.id),
        "activity": [{"action": e.action, "at": e.created_at.isoformat()}
                     for e in repository.list_events(db, user.id)],
    }


def delete_account(db: Session, user: User, password: str) -> None:
    _confirm_password(user, password)
    user_id = user.id
    db.delete(user)  # the database removes everything the user owns
    db.commit()
    files.remove_user_folder(user_id)
