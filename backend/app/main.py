from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.config import settings
from backend.app.db import models  # noqa: F401  (ги регистрира табелите)
from backend.app.db.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # При старт: ги креира табелите ако не постојат
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Speech Diarization API",
    description="Upload на аудио/видео, транскрипција и препознавање говорници",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    """Проверка дали серверот работи."""
    return {
        "status": "ok",
        "stt_model": settings.STT_MODEL,
        "allowed_extensions": settings.allowed_extensions_list,
    }
