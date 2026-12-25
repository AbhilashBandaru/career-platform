"""Background worker: runs queued tasks one at a time (file reading and AI work).

Run with: python -m app.worker
"""
import json
import logging
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.ai.structured import AIError
from app.career import service as career
from app.core import database
from app.core.config import get_settings
from app.documents import service as documents
from app.files import storage
from app.files.models import FileText, StoredFile, Task
from app.files.parsing import ParseError
from app.interview import service as interviews
from app.jobs import service as jobs
from app.resume import service as resume

MAX_ATTEMPTS = 3
STALE_AFTER = timedelta(minutes=8)  # longer than two AI calls or one parse
BACKEND = Path(__file__).resolve().parents[1]
logger = logging.getLogger("worker")


def run_parser(path: Path, kind: str) -> list[str]:
    try:
        done = subprocess.run(
            [sys.executable, "-m", "app.files.parsing", str(path), kind],
            cwd=BACKEND, capture_output=True, text=True,
            timeout=get_settings().parse_timeout_seconds,
        )
    except subprocess.TimeoutExpired:
        raise ParseError("Reading the file took too long.") from None
    if done.returncode != 0:
        raise RuntimeError(f"Parser crashed: {done.stderr[-2000:]}")
    result = json.loads(done.stdout.strip().splitlines()[-1])
    if "error" in result:
        raise ParseError(result["error"])
    return result["pages"]


def recover_stale(db: Session) -> None:
    """A task left "running" means the worker was stopped part way through."""
    old = datetime.now(timezone.utc) - STALE_AFTER
    stale = (Task.status == "running", Task.updated_at < old)
    db.execute(update(Task).where(*stale, Task.attempts >= MAX_ATTEMPTS)
               .values(status="failed", error="Processing stopped repeatedly."))
    db.execute(update(Task).where(*stale).values(status="queued"))
    db.commit()


def claim(db: Session) -> Task | None:
    # SKIP LOCKED lets two workers run without ever taking the same task.
    task = db.scalar(select(Task).where(Task.status == "queued").order_by(Task.created_at)
                     .limit(1).with_for_update(skip_locked=True))
    if task:
        task.status, task.attempts = "running", task.attempts + 1
    db.commit()
    return task


def finish(db: Session, task_id: uuid.UUID, status: str, error: str | None = None,
           pages: list[str] | None = None) -> None:
    task = db.get(Task, task_id, with_for_update=True, populate_existing=True)
    if not task:  # the user deleted the file while it was being processed
        db.rollback()
        return
    if pages is not None:
        db.merge(FileText(file_id=task.file_id, pages=pages, char_count=sum(map(len, pages))))
    task.status, task.error = status, error
    db.commit()


def execute(db: Session, task: Task) -> None:
    """Do the work for one claimed task and record success."""
    if task.type == "parse":
        file = db.get(StoredFile, task.file_id)
        if not file:
            return
        path, kind = storage.path_for(file.user_id, file.id), file.kind
        db.commit()  # do not hold a transaction open while working
        finish(db, task.id, "succeeded", pages=run_parser(path, kind))
    elif task.type == "job":
        jobs.run_task(db, task.job_id)
        finish(db, task.id, "succeeded")
    elif task.type == "index":
        documents.index_document(db, task.document_id)
        finish(db, task.id, "succeeded")
    elif task.type == "answer":
        documents.answer_message(db, task.message_id)
        finish(db, task.id, "succeeded")
    elif task.type == "questions":
        interviews.prepare_questions(db, task.session_id)
        finish(db, task.id, "succeeded")
    elif task.type == "assess":
        interviews.assess_answer(db, task.question_id)
        finish(db, task.id, "succeeded")
    elif task.type == "plan":
        career.prepare_tasks(db, task.goal_id)
        finish(db, task.id, "succeeded")
    else:
        resume.run_task(db, task.type, task.version_id)
        finish(db, task.id, "succeeded")


def run_once() -> bool:
    """Process one task. Returns False when there was nothing to do."""
    with Session(database.get_engine(), expire_on_commit=False) as db:
        recover_stale(db)
        task = claim(db)
        if not task:
            return False
        try:
            execute(db, task)
        except (ParseError, AIError) as exc:  # expected failures with a safe message
            db.rollback()
            finish(db, task.id, "failed", str(exc))
        except Exception:
            logger.exception("Task %s failed", task.id)
            db.rollback()
            again = task.attempts < MAX_ATTEMPTS
            finish(db, task.id, "queued" if again else "failed",
                   None if again else "Processing failed. Try again.")
        return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger.info("Worker started. Press Ctrl+C to stop.")
    while True:
        try:
            if not run_once():
                time.sleep(1)
        except KeyboardInterrupt:
            return
        except Exception:
            logger.exception("Worker cannot reach the database. Retrying.")
            time.sleep(5)


if __name__ == "__main__":
    main()
