import logging

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.auth.routes import router as auth_router
from app.career.routes import router as career_router
from app.core.errors import install_error_handling
from app.documents.routes import router as documents_router
from app.files.routes import limit_upload_size
from app.files.routes import router as files_router
from app.health import router as health_router
from app.interview.routes import router as interview_router
from app.jobs.routes import router as jobs_router
from app.resume.routes import router as resume_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    app = FastAPI(title="AI Career Intelligence Platform", version="0.8.0")
    app.middleware("http")(limit_upload_size)  # inside error handling, before body parsing
    install_error_handling(app)
    # Rejects requests addressed to any other host name (DNS rebinding protection).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(files_router)
    app.include_router(resume_router)
    app.include_router(jobs_router)
    app.include_router(documents_router)
    app.include_router(interview_router)
    app.include_router(career_router)
    return app


app = create_app()
