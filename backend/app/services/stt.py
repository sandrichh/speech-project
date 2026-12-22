from backend.app.config import settings
from backend.app.services.diarization import Turn

_MOCK_TEXTS = [
    "Здраво, денес ќе разговараме за новиот проект.",
    "Секако, можеме да започнеме.",
    "Прво да видиме што е завршено до сега.",
    "Системот веќе прима аудио и видео.",
]


def transcribe(wav_path: str, turns: list[Turn]) -> list[str]:
    """За секој дел (turn) враќа текст. Моделот се бира со STT_MODEL во .env."""
    if settings.STT_MODEL == "mock":
        # ЛАЖЕН текст, нема врска со снимката
        return [f"[MOCK] {_MOCK_TEXTS[i % len(_MOCK_TEXTS)]}" for i in range(len(turns))]
    # Подоцна тука доаѓаат Moonshine и Whisper (vezilka-ai)
    raise NotImplementedError(f"Непознат STT_MODEL: {settings.STT_MODEL}")
