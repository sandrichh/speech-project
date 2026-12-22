import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from backend.app.api.auth import router as auth_router
from backend.app.api.jobs import router as jobs_router
from backend.app.config import settings
from backend.app.db import models  # noqa: F401  (ги регистрира табелите)
from backend.app.db.database import Base, engine
from backend.app.services.pipeline import fail_interrupted_jobs
from backend.app.storage import s3

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # При старт: ги креира табелите ако не постојат
    Base.metadata.create_all(bind=engine)
    fail_interrupted_jobs()
    # При старт: го креира S3 bucket-от ако не постои
    try:
        s3.ensure_bucket()
    except Exception as e:  # апликацијата работи и ако S3 е исклучен, но upload нема да оди
        log.warning("S3 не е достапен: %s", e)
    yield


app = FastAPI(
    title="Speech Diarization API",
    description="Upload на аудио/видео, транскрипција и препознавање говорници",
    version="0.1.0",
    lifespan=lifespan,
)

# ---------- Рути ----------
app.include_router(auth_router)
app.include_router(jobs_router)


@app.get("/", include_in_schema=False)
def root():
    """Почетна адреса -> Swagger документација."""
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["System"])
def health():
    """Проверка дали серверот работи."""
    return {
        "status": "ok",
        "stt_model": settings.STT_MODEL,
        "allowed_extensions": settings.allowed_extensions_list,
    }
