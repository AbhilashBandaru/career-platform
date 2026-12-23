from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.ai.ollama import OllamaClient, OllamaError
from app.core.config import get_settings
from app.core.database import check_database

router = APIRouter(prefix="/api/v1/health", tags=["system"])


class Check(BaseModel):
    ok: bool
    message: str


class Health(BaseModel):
    status: str
    database: Check
    ai_model: Check


def check_ai_model() -> tuple[bool, str]:
    settings = get_settings()
    try:
        models = OllamaClient(settings.ollama_url).installed_models()
    except OllamaError:
        return False, "Ollama is not running."
    if settings.ollama_model not in models:
        return False, f"Model missing. Run: ollama pull {settings.ollama_model}"
    return True, f"{settings.ollama_model} is installed"


@router.get("/live")
def live() -> dict:
    """Is the web server running? Checks nothing else."""
    return {"status": "ok"}


# A normal "def" lets FastAPI run these blocking checks in a thread pool.
@router.get("", response_model=Health)
def health(response: Response) -> Health:
    db_ok, db_message = check_database()
    ai_ok, ai_message = check_ai_model()
    if not db_ok:
        status, response.status_code = "down", 503  # the app cannot work without data
    else:
        status = "ok" if ai_ok else "degraded"      # non-AI features would still work
    return Health(
        status=status,
        database=Check(ok=db_ok, message=db_message),
        ai_model=Check(ok=ai_ok, message=ai_message),
    )
