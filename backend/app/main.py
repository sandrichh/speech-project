from fastapi import FastAPI

from backend.app.config import settings

app = FastAPI(
    title="Speech Diarization API",
    description="Upload на аудио/видео, транскрипција и препознавање говорници",
    version="0.1.0",
)


@app.get("/health")
def health():
    """Проверка дали серверот работи."""
    return {
        "status": "ok",
        "stt_model": settings.STT_MODEL,
        "allowed_extensions": settings.allowed_extensions_list,
    }
