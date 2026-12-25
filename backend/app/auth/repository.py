"""All account database queries. Queries for user data always filter by user_id."""
import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.auth.models import AuditEvent, User, UserSession


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def find_session(db: Session, token_hash: str, now: datetime) -> tuple[UserSession, User] | None:
    row = db.execute(
        select(UserSession, User).join(User, User.id == UserSession.user_id).where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    ).first()
    return (row[0], row[1]) if row else None


def revoke_sessions(db: Session, user_id: uuid.UUID, now: datetime, keep: uuid.UUID | None = None) -> None:
    query = update(UserSession).where(
        UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if keep:
        query = query.where(UserSession.id != keep)
    db.execute(query.values(revoked_at=now))


def list_sessions(db: Session, user_id: uuid.UUID) -> list[UserSession]:
    return list(db.scalars(select(UserSession).where(UserSession.user_id == user_id)
                           .order_by(UserSession.created_at)))


def list_events(db: Session, user_id: uuid.UUID) -> list[AuditEvent]:
    return list(db.scalars(select(AuditEvent).where(AuditEvent.user_id == user_id)
                           .order_by(AuditEvent.created_at)))


def delete_expired_sessions(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    db.execute(delete(UserSession).where(UserSession.user_id == user_id, UserSession.expires_at <= now))


def record(db: Session, user_id: uuid.UUID, action: str) -> None:
    db.add(AuditEvent(user_id=user_id, action=action))
