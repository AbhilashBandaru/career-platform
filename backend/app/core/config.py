"""All settings come from environment variables or the .env file at the project root."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3.5:4b"
    # Set to true only when the app is served over HTTPS.
    cookie_secure: bool = False
    frontend_dir: Path = ENV_FILE.parent / "frontend" / "dist"
    session_days: int = 7
    upload_dir: Path = ENV_FILE.parent / "data" / "uploads"
    max_upload_bytes: int = 5 * 1024 * 1024
    max_files_per_user: int = 100
    parse_timeout_seconds: int = 60
    models_dir: Path = ENV_FILE.parent / "data" / "models"
    # Passages scoring below this never reach the model. Low on purpose: in evals.rag_eval the
    # model refused unanswerable questions itself, while -8 wrongly refused a good one.
    min_rerank_score: float = -20.0
    # Browser pages allowed to send changes to the API.
    allowed_origins: list[str] = [
        "http://127.0.0.1:5173", "http://localhost:5173",
        "http://127.0.0.1:8000", "http://localhost:8000",
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
