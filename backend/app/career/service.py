"""Connects the other modules. Every query is limited to the owner."""
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.career import coach, planner
from app.career.catalogue import default_tasks
from app.career.models import Goal, RoadmapItem
from app.career.schemas import GoalIn
from app.core.errors import ApiError
from app.files.models import StoredFile, Task
from app.interview import service as interviews
from app.jobs.models import Job, JobMatch
from app.jobs.skills import canonical
from app.resume.models import Resume, ResumeVersion

MAX_GOALS = 10


def profile(db: Session, user_id: uuid.UUID) -> dict:
    """Skills you have (latest reviewed resumes) and skills your matched jobs still want."""
    have: set[str] = set()
    for resume_id in db.scalars(select(Resume.id).where(Resume.user_id == user_id)):
        version = db.scalar(select(ResumeVersion).where(
            ResumeVersion.resume_id == resume_id, ResumeVersion.confirmed_at.is_not(None))
            .order_by(ResumeVersion.number.desc()).limit(1))
        if version:
            have |= planner.known_skills(version.data["skills"])

    wanted: dict[str, dict] = {}
    for job in db.scalars(select(Job).where(Job.user_id == user_id)):
        match = db.scalar(select(JobMatch).where(JobMatch.job_id == job.id)
                          .order_by(JobMatch.created_at.desc()).limit(1))
        for item in match.result["skills"] if match else []:
            name = canonical(item["skill"])
            if item["status"] == "matched" or name in have:
                continue
            entry = wanted.setdefault(name, {"demand": 0, "jobs": 0, "partial": True})
            entry["jobs"] += 1
            entry["demand"] += 2 if item["kind"] == "required" else 1
            entry["partial"] &= item["status"] == "partial"
    gaps = [{"skill": name, **info} for name, info in wanted.items()]
    return {"have": sorted(have), "gaps": sorted(gaps, key=lambda g: (-g["demand"], g["skill"]))}


def _goal(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> Goal:
    goal = db.scalar(select(Goal).where(Goal.id == goal_id, Goal.user_id == user_id).with_for_update())
    if not goal:
        raise ApiError(404, "not_found", "Goal not found.")
    return goal


def _items(db: Session, goal_id: uuid.UUID) -> list[RoadmapItem]:
    return list(db.scalars(select(RoadmapItem).where(RoadmapItem.goal_id == goal_id)
                           .order_by(RoadmapItem.position)))


def _task(db: Session, goal_id: uuid.UUID) -> Task | None:
    return db.scalar(select(Task).where(Task.goal_id == goal_id).order_by(Task.created_at.desc()).limit(1))


def view(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> dict:
    goal = _goal(db, user_id, goal_id)
    items = _items(db, goal.id)
    task = _task(db, goal.id)
    total = sum(i.hours for i in items)
    done = sum(i.hours for i in items if i.done_at)
    return {
        "id": str(goal.id), "target_role": goal.target_role, "hours_per_week": goal.hours_per_week,
        "deadline": goal.deadline.isoformat(), "extra_skills": goal.extra_skills,
        "progress": round(100 * done / total) if total else 0,
        "hours_left": total - done,
        "over_deadline": sum(1 for i in items if i.week is None and not i.done_at),
        "planning": {"status": task.status, "error": task.error} if task else None,
        "items": [{"id": str(i.id), "skill": i.skill, "hours": i.hours, "week": i.week, "reason": i.reason,
                   "url": i.url, "tasks": i.tasks, "tailored": i.tailored, "done": bool(i.done_at)}
                  for i in items],
    }


def _build(db: Session, user_id: uuid.UUID, goal: Goal) -> None:
    """(Re)build unfinished items. Finished ones are kept and count as known."""
    finished = [i for i in _items(db, goal.id) if i.done_at]
    state = profile(db, user_id)
    known = set(state["have"]) | {i.skill for i in finished}
    gaps = {}
    for name in planner.known_skills(goal.extra_skills):
        gaps[name] = {"demand": 3, "partial": False, "reason": "You chose this skill"}
    for gap in state["gaps"]:
        entry = gaps.setdefault(gap["skill"], {"demand": 0, "partial": gap["partial"], "reason": ""})
        entry["demand"] += gap["demand"]
        entry["reason"] = f"Wanted by {gap['jobs']} of your matched jobs"
    gaps = {name[:60]: info for name, info in gaps.items() if name not in known}
    if not gaps and not finished:
        raise ApiError(409, "no_gaps", "No skill gaps found. Match a job first, or add skills to learn.")

    previous = {i.skill: (i.tasks, i.tailored) for i in _items(db, goal.id)}
    db.execute(delete(RoadmapItem).where(RoadmapItem.goal_id == goal.id, RoadmapItem.done_at.is_(None)))
    planned = planner.schedule(planner.order(gaps, known), goal.hours_per_week, goal.deadline, date.today())
    for number, item in enumerate(finished):
        item.position = number
    for number, item in enumerate(planned, len(finished)):
        tasks, tailored = previous.get(item["skill"], (default_tasks(item["skill"]), False))
        db.add(RoadmapItem(goal_id=goal.id, position=number, tasks=tasks, tailored=tailored, **item))
    db.flush()
    task = _task(db, goal.id)
    if any(not i.tailored for i in _items(db, goal.id) if not i.done_at) and not (
            task and task.status in ("queued", "running")):
        db.add(Task(type="plan", goal_id=goal.id))


def create_goal(db: Session, user_id: uuid.UUID, body: GoalIn) -> dict:
    if db.scalar(select(func.count()).select_from(Goal).where(Goal.user_id == user_id)) >= MAX_GOALS:
        raise ApiError(409, "goal_limit", "Goal limit reached. Delete one first.")
    goal = Goal(user_id=user_id, **body.model_dump())
    db.add(goal)
    db.flush()
    _build(db, user_id, goal)
    db.commit()
    return view(db, user_id, goal.id)


def replan(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, body: GoalIn) -> dict:
    goal = _goal(db, user_id, goal_id)
    for key, value in body.model_dump().items():
        setattr(goal, key, value)
    _build(db, user_id, goal)
    db.commit()
    return view(db, user_id, goal.id)


def list_goals(db: Session, user_id: uuid.UUID) -> list[dict]:
    ids = db.scalars(select(Goal.id).where(Goal.user_id == user_id).order_by(Goal.created_at.desc()))
    return [view(db, user_id, goal_id) for goal_id in list(ids)]


def set_done(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, item_id: uuid.UUID, done: bool) -> dict:
    _goal(db, user_id, goal_id)
    item = db.scalar(select(RoadmapItem).where(RoadmapItem.id == item_id, RoadmapItem.goal_id == goal_id))
    if not item:
        raise ApiError(404, "not_found", "Item not found.")
    item.done_at = datetime.now(timezone.utc) if done else None
    db.commit()
    return view(db, user_id, goal_id)


def remove(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    db.delete(_goal(db, user_id, goal_id))
    db.commit()


def dashboard(db: Session, user_id: uuid.UUID) -> dict:
    scores = db.execute(
        select(ResumeVersion.analysis).join(Resume, Resume.id == ResumeVersion.resume_id)
        .where(Resume.user_id == user_id, ResumeVersion.analysis.is_not(None))
        .order_by(ResumeVersion.created_at.desc()).limit(1)).scalar()
    statuses = dict(db.execute(select(Job.status, func.count()).where(Job.user_id == user_id)
                               .group_by(Job.status)).all())
    best = [m.result["score"] for m in db.scalars(
        select(JobMatch).join(Job, Job.id == JobMatch.job_id).where(Job.user_id == user_id))]
    practice = [s for s in interviews.list_sessions(db, user_id) if s["overall"] is not None]
    goals = list_goals(db, user_id)
    return {
        "files": db.scalar(select(func.count()).select_from(StoredFile).where(StoredFile.user_id == user_id)),
        "resume_score": scores["score"] if scores else None,
        "jobs": statuses, "best_match": max(best, default=None),
        "interviews": len(practice), "latest_interview": practice[0]["overall"] if practice else None,
        "goals": [{"target_role": g["target_role"], "progress": g["progress"]} for g in goals],
        "profile": profile(db, user_id),
    }


def prepare_tasks(db: Session, goal_id: uuid.UUID) -> None:
    """Worker: tailor the practice tasks. The plan itself already exists without the AI."""
    goal = db.get(Goal, goal_id)
    if not goal:
        return
    wanted = [i.skill for i in _items(db, goal.id) if not i.tailored and not i.done_at][:coach.BATCH]
    role, known = goal.target_role, profile(db, goal.user_id)["have"]
    db.commit()
    tasks = coach.practice_tasks(role, known, wanted) if wanted else {}
    if db.get(Goal, goal_id, with_for_update=True, populate_existing=True):
        for item in _items(db, goal_id):
            if item.skill in tasks:
                item.tasks, item.tailored = tasks[item.skill], True
    db.commit()


def export_goals(db: Session, user_id: uuid.UUID) -> list[dict]:
    return list_goals(db, user_id)
