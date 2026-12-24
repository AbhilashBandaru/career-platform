"""A small state machine: prepare questions, take one answer at a time, assess, finish.

The model never chooses what happens next on its own: code decides, with fixed limits.
"""
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.files.models import Task
from app.interview import coach
from app.interview.models import InterviewQuestion, InterviewSession
from app.interview.schemas import NewSession
from app.jobs.models import Job
from app.resume import service as resume_service
from app.resume.models import ResumeVersion

MAX_SESSIONS = 50
MAX_FOLLOW_UPS = 3


def _session(db: Session, user_id: uuid.UUID, session_id: uuid.UUID, lock: bool = False) -> InterviewSession:
    query = select(InterviewSession).where(InterviewSession.id == session_id,
                                           InterviewSession.user_id == user_id)
    found = db.scalar(query.with_for_update() if lock else query)
    if not found:
        raise ApiError(404, "not_found", "Interview not found.")
    return found


def _questions(db: Session, session_id: uuid.UUID) -> list[InterviewQuestion]:
    return list(db.scalars(select(InterviewQuestion).where(InterviewQuestion.session_id == session_id)
                           .order_by(InterviewQuestion.position)))


def _task(db: Session, column, value: uuid.UUID) -> Task | None:
    return db.scalar(select(Task).where(column == value).order_by(Task.created_at.desc()).limit(1))


def view(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> dict:
    session = _session(db, user_id, session_id)
    job = db.get(Job, session.job_id)
    questions = _questions(db, session.id)
    preparing = _task(db, Task.session_id, session.id)

    shown, waiting, problem, current = [], False, None, None
    for q in questions:
        task = _task(db, Task.question_id, q.id) if q.answer and not q.feedback else None
        shown.append({"id": str(q.id), "category": q.category, "text": q.text, "follow_up": q.follow_up,
                      "answer": q.answer, "feedback": q.feedback})
        if task and task.status in ("queued", "running"):
            waiting = True
            break
        if task and task.status == "failed":
            problem = task.error
            break
        if not q.answer:
            current = str(q.id)
            break  # later questions stay hidden

    if session.finished_at:
        status, current, problem, waiting = "completed", None, None, False
        shown = [s for s in shown if s["answer"]]
    elif not questions:
        failed = preparing and preparing.status == "failed"
        status, problem = ("failed", preparing.error) if failed else ("preparing", None)
    elif current or waiting or problem:
        status = "active"
    else:
        status = "completed"

    return {
        "id": str(session.id), "job_title": (job.data or {}).get("title", "Job"), "kind": session.kind,
        "status": status, "waiting": waiting, "error": problem, "current_question_id": current,
        "questions": shown,
        "report": coach.report([q.feedback for q in questions if q.feedback])
        if status == "completed" else None,
    }


def list_sessions(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(InterviewSession).where(InterviewSession.user_id == user_id)
                      .order_by(InterviewSession.created_at.desc()))
    result = []
    for session in rows:
        state = view(db, user_id, session.id)
        result.append({"id": state["id"], "job_title": state["job_title"], "kind": state["kind"],
                       "status": state["status"],
                       "overall": state["report"]["overall"] if state["report"] else None,
                       "created_at": session.created_at.isoformat()})
    return result


def create(db: Session, user_id: uuid.UUID, body: NewSession) -> dict:
    count = db.scalar(select(func.count()).select_from(InterviewSession)
                      .where(InterviewSession.user_id == user_id))
    if count >= MAX_SESSIONS:
        raise ApiError(409, "session_limit", "Interview limit reached. Delete one first.")
    job = db.scalar(select(Job).where(Job.id == body.job_id, Job.user_id == user_id))
    if not job:
        raise ApiError(404, "not_found", "Job not found.")
    version = resume_service.owned_version(db, user_id, body.version_id)
    if job.confirmed_at is None or version.confirmed_at is None:
        raise ApiError(409, "not_confirmed", "Review and save both the job and the resume first.")
    session = InterviewSession(user_id=user_id, job_id=job.id, version_id=version.id, kind=body.kind)
    db.add(session)
    db.flush()
    db.add(Task(type="questions", session_id=session.id))
    db.commit()
    return view(db, user_id, session.id)


def answer(db: Session, user_id: uuid.UUID, session_id: uuid.UUID, question_id: uuid.UUID, text: str) -> dict:
    _session(db, user_id, session_id, lock=True)  # one answer at a time
    state = view(db, user_id, session_id)
    if state["current_question_id"] != str(question_id):
        if not any(q.id == question_id for q in _questions(db, session_id)):
            raise ApiError(404, "not_found", "Question not found.")
        raise ApiError(409, "not_current", "That is not the current question.")
    question = db.get(InterviewQuestion, question_id)
    question.answer = text.replace("\x00", "")  # saved before the AI is involved
    db.add(Task(type="assess", question_id=question.id))
    db.commit()
    return view(db, user_id, session_id)


def retry(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> dict:
    _session(db, user_id, session_id, lock=True)
    state = view(db, user_id, session_id)
    if state["status"] == "failed":
        db.add(Task(type="questions", session_id=session_id))
    elif state["error"]:
        db.add(Task(type="assess", question_id=uuid.UUID(state["questions"][-1]["id"])))
    else:
        raise ApiError(409, "not_failed", "There is nothing to retry.")
    db.commit()
    return view(db, user_id, session_id)


def finish(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> dict:
    session = _session(db, user_id, session_id, lock=True)
    state = view(db, user_id, session_id)
    if state["status"] != "active" or state["waiting"]:
        raise ApiError(409, "cannot_finish", "This interview cannot be finished right now.")
    session.finished_at = datetime.now(timezone.utc)
    db.commit()
    return view(db, user_id, session_id)


def remove(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
    db.delete(_session(db, user_id, session_id))
    db.commit()


def prepare_questions(db: Session, session_id: uuid.UUID) -> None:
    """Worker."""
    session = db.get(InterviewSession, session_id)
    if not session:
        return
    job, version = db.get(Job, session.job_id), db.get(ResumeVersion, session.version_id)
    resume = {k: version.data[k] for k in ("skills", "experience", "projects", "education")}
    material = json.dumps({"job": job.data, "resume": resume}, ensure_ascii=False)[:12_000]
    kind = session.kind
    db.commit()  # the model is slow; hold no transaction
    generated = coach.questions(material, kind)
    session = db.get(InterviewSession, session_id, with_for_update=True, populate_existing=True)
    if session and not _questions(db, session_id):
        for number, item in enumerate(generated, 1):
            db.add(InterviewQuestion(session_id=session_id, position=number * 10, **item))
    db.commit()


def assess_answer(db: Session, question_id: uuid.UUID) -> None:
    """Worker."""
    question = db.get(InterviewQuestion, question_id)
    if not question or question.feedback:
        return
    text, reply, session_id = question.text, question.answer, question.session_id
    db.commit()
    feedback = coach.assess(text, reply)
    db.get(InterviewSession, session_id, with_for_update=True)
    question = db.get(InterviewQuestion, question_id, populate_existing=True)
    if not question or question.feedback:
        db.commit()
        return
    question.feedback = feedback
    used = sum(q.follow_up for q in _questions(db, session_id))
    # A follow-up never gets its own follow-up.
    if feedback["follow_up"] and not question.follow_up and used < MAX_FOLLOW_UPS:
        db.add(InterviewQuestion(session_id=session_id, position=question.position + 5,
                                 category=question.category, text=feedback["follow_up"], follow_up=True))
    db.commit()


def export_sessions(db: Session, user_id: uuid.UUID) -> list[dict]:
    ids = db.scalars(select(InterviewSession.id).where(InterviewSession.user_id == user_id))
    return [view(db, user_id, session_id) for session_id in ids]
