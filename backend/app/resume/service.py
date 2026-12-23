"""Resume rules. Every lookup is limited to the owner."""
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.files.models import FileText, StoredFile, Task
from app.resume import ai, rules
from app.resume.models import Finding, Resume, ResumeVersion
from app.resume.schemas import ResumeData

MAX_SUGGESTIONS = 6


def _missing() -> ApiError:
    return ApiError(404, "not_found", "Not found.")


def _resume(db: Session, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    found = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
    if not found:
        raise _missing()
    return found


def _version(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> tuple[ResumeVersion, Resume]:
    row = db.execute(
        select(ResumeVersion, Resume).join(Resume, Resume.id == ResumeVersion.resume_id)
        .where(ResumeVersion.id == version_id, Resume.user_id == user_id)).first()
    if not row:
        raise _missing()
    return row[0], row[1]


def owned_version(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> ResumeVersion:
    return _version(db, user_id, version_id)[0]


def _source(db: Session, file_id: uuid.UUID) -> str:
    text = db.get(FileText, file_id)
    return "\n".join(text.pages) if text else ""


def _task(db: Session, version_id: uuid.UUID, kind: str) -> Task | None:
    return db.scalar(select(Task).where(Task.version_id == version_id, Task.type == kind)
                     .order_by(Task.created_at.desc()).limit(1))


def _queue(db: Session, version_id: uuid.UUID, kind: str) -> None:
    task = _task(db, version_id, kind)
    if task and task.status in ("queued", "running"):
        raise ApiError(409, "already_running", "This is already in progress.")
    db.add(Task(type=kind, version_id=version_id))


def _job(task: Task | None) -> dict | None:
    return {"status": task.status, "error": task.error} if task else None


def _findings(db: Session, version_id: uuid.UUID) -> list[Finding]:
    return list(db.scalars(select(Finding).where(Finding.version_id == version_id)
                           .order_by(Finding.position)))


def view_version(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version, resume = _version(db, user_id, version_id)
    data = ResumeData(**version.data) if version.data else None
    analysis = version.analysis
    return {
        "id": str(version.id), "resume_id": str(resume.id), "number": version.number,
        "confirmed": version.confirmed_at is not None, "data": version.data,
        "unverified": rules.unverified(data, _source(db, resume.file_id)) if data else [],
        "extraction": _job(_task(db, version.id, "extract")),
        "suggestions": _job(_task(db, version.id, "suggest")),
        "score": analysis["score"] if analysis else None,
        "rules": analysis["rules"] if analysis else [],
        "findings": [{"id": str(f.id), "rule": f.rule, "message": f.message, "evidence": f.evidence,
                      "suggestion": f.suggestion, "decision": f.decision}
                     for f in _findings(db, version.id)],
    }


def create(db: Session, user_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    file = db.scalar(select(StoredFile).where(StoredFile.id == file_id, StoredFile.user_id == user_id)
                     .with_for_update())
    if not file:
        raise _missing()
    if not db.get(FileText, file.id):
        raise ApiError(409, "not_ready", "Wait until the file is ready.")
    if db.scalar(select(Resume.id).where(Resume.file_id == file.id)):
        raise ApiError(409, "duplicate_resume", "This file is already a resume.")
    resume = Resume(user_id=user_id, file_id=file.id, title=file.name)
    db.add(resume)
    db.flush()
    version = ResumeVersion(resume_id=resume.id, number=1)
    db.add(version)
    db.flush()
    _queue(db, version.id, "extract")
    db.commit()
    return view_version(db, user_id, version.id)


def list_resumes(db: Session, user_id: uuid.UUID) -> list[dict]:
    result = []
    for resume in db.scalars(select(Resume).where(Resume.user_id == user_id)
                             .order_by(Resume.created_at.desc())):
        versions = db.scalars(select(ResumeVersion).where(ResumeVersion.resume_id == resume.id)
                              .order_by(ResumeVersion.number.desc()))
        result.append({
            "id": str(resume.id), "title": resume.title, "file_id": str(resume.file_id),
            "versions": [{"id": str(v.id), "number": v.number, "confirmed": v.confirmed_at is not None,
                          "score": v.analysis["score"] if v.analysis else None} for v in versions],
        })
    return result


def retry_extraction(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version, _ = _version(db, user_id, version_id)
    if version.data:
        raise ApiError(409, "already_read", "This version has already been read.")
    _queue(db, version.id, "extract")
    db.commit()
    return view_version(db, user_id, version.id)


def _new_version(db: Session, resume_id: uuid.UUID, data: dict) -> ResumeVersion:
    db.execute(select(Resume.id).where(Resume.id == resume_id).with_for_update())
    last = db.scalar(select(func.max(ResumeVersion.number)).where(ResumeVersion.resume_id == resume_id))
    version = ResumeVersion(resume_id=resume_id, number=last + 1, data=data,
                            confirmed_at=datetime.now(timezone.utc))
    db.add(version)
    db.flush()
    return version


def save(db: Session, user_id: uuid.UUID, version_id: uuid.UUID, data: ResumeData) -> dict:
    """The first review confirms the version; later edits make a new one."""
    version, resume = _version(db, user_id, version_id)
    values = data.model_dump()
    if len(json.dumps(values)) > 60_000:
        raise ApiError(413, "too_large", "The resume data is too large.")
    if version.confirmed_at is None:
        running = _task(db, version.id, "extract")
        if running and running.status in ("queued", "running"):
            raise ApiError(409, "not_ready", "The file is still being read.")
        version.data, version.confirmed_at = values, datetime.now(timezone.utc)
    elif version.data != values:
        version = _new_version(db, resume.id, values)
    db.commit()
    return view_version(db, user_id, version.id)


def _confirmed(version: ResumeVersion) -> ResumeData:
    if version.confirmed_at is None:
        raise ApiError(409, "not_confirmed", "Review and save the details first.")
    return ResumeData(**version.data)


def analyse(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version, resume = _version(db, user_id, version_id)
    result = rules.analyse(_confirmed(version), _source(db, resume.file_id))
    db.execute(delete(Finding).where(Finding.version_id == version.id))
    for position, item in enumerate(result.pop("findings")):
        db.add(Finding(version_id=version.id, position=position, **item))
    version.analysis = result
    db.commit()
    return view_version(db, user_id, version.id)


def suggest(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version, _ = _version(db, user_id, version_id)
    _confirmed(version)
    if not any(f.evidence for f in _findings(db, version.id)):
        raise ApiError(409, "nothing_to_improve", "Run the analysis first; only weak bullets get suggestions.")
    _queue(db, version.id, "suggest")
    db.commit()
    return view_version(db, user_id, version.id)


def decide(db: Session, user_id: uuid.UUID, finding_id: uuid.UUID, decision: str) -> dict:
    finding = db.get(Finding, finding_id)
    if not finding:
        raise _missing()
    _version(db, user_id, finding.version_id)  # ownership
    if not finding.suggestion:
        raise ApiError(409, "no_suggestion", "There is no suggestion to decide on.")
    finding.decision = decision
    db.commit()
    return view_version(db, user_id, finding.version_id)


def apply(db: Session, user_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version, resume = _version(db, user_id, version_id)
    data = _confirmed(version).model_dump()
    accepted = {f.evidence: f.suggestion for f in _findings(db, version.id) if f.decision == "accepted"}
    if not accepted:
        raise ApiError(409, "nothing_accepted", "Accept at least one suggestion first.")
    for item in [*data["experience"], *data["projects"]]:
        item["bullets"] = [accepted.get(b, b) for b in item["bullets"]]
    new = _new_version(db, resume.id, data)
    db.commit()
    return view_version(db, user_id, new.id)


def remove(db: Session, user_id: uuid.UUID, resume_id: uuid.UUID) -> None:
    db.delete(_resume(db, user_id, resume_id))
    db.commit()


def run_task(db: Session, kind: str, version_id: uuid.UUID) -> None:
    """Called by the worker. The AI call happens outside any database transaction."""
    version = db.get(ResumeVersion, version_id)
    if not version:
        return
    source = _source(db, db.get(Resume, version.resume_id).file_id)
    weak = list(dict.fromkeys(f.evidence for f in _findings(db, version_id) if f.evidence))
    db.commit()
    if kind == "extract":
        data = ai.extract(source).model_dump()
        version = db.get(ResumeVersion, version_id, with_for_update=True, populate_existing=True)
        if version and version.confirmed_at is None:  # never overwrite the user's own edits
            version.data = data
            version.model = f"{get_settings().ollama_model} {ai.PROMPT_VERSION}"
    elif kind == "suggest":
        suggestions = ai.rewrite(weak[:MAX_SUGGESTIONS])
        if not suggestions:
            raise ai.AIError("No safe suggestion was produced. Your wording was left unchanged.")
        used = set()
        for finding in _findings(db, version_id):
            if finding.evidence in suggestions and finding.evidence not in used:
                finding.suggestion, finding.decision = suggestions[finding.evidence], "pending"
                used.add(finding.evidence)
    db.commit()


def export_resumes(db: Session, user_id: uuid.UUID) -> list[dict]:
    return [{**resume, "versions": [view_version(db, user_id, uuid.UUID(v["id"]))
                                    for v in resume["versions"]]}
            for resume in list_resumes(db, user_id)]
