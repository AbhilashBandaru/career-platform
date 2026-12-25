import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.interview.models import InterviewSession  # noqa: F401  (registers related tables)

Timestamp = DateTime(timezone=True)


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_role: Mapped[str] = mapped_column(String(100))
    hours_per_week: Mapped[int]
    deadline: Mapped[date]
    extra_skills: Mapped[list] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())


class RoadmapItem(Base):
    __tablename__ = "roadmap_items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    goal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"))
    position: Mapped[int]
    skill: Mapped[str] = mapped_column(String(60))
    hours: Mapped[int]
    week: Mapped[int | None]
    reason: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(200))
    tasks: Mapped[list] = mapped_column(JSONB)
    tailored: Mapped[bool] = mapped_column(default=False)
    done_at: Mapped[datetime | None] = mapped_column(Timestamp)
