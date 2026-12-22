import wave
from dataclasses import dataclass

from backend.app.config import settings


@dataclass
class Turn:
    """Еден дел од снимката во кој зборува еден говорник."""
    start: float   # секунди
    end: float
    label: str     # SPEAKER_00, SPEAKER_01 ...


def diarize(wav_path: str) -> list[Turn]:
    """Кој зборува кога. Моделот се бира со DIARIZATION_MODEL во .env."""
    if settings.DIARIZATION_MODEL == "mock":
        return _mock(wav_path)
    # Подоцна тука доаѓа PyAnnote
    raise NotImplementedError(f"Непознат DIARIZATION_MODEL: {settings.DIARIZATION_MODEL}")


def _mock(wav_path: str) -> list[Turn]:
    """ЛАЖЕН резултат: двајца говорници се менуваат на секои ~4 секунди."""
    with wave.open(wav_path) as w:
        duration = w.getnframes() / w.getframerate()

    count = max(2, round(duration / 4))
    step = duration / count
    return [
        Turn(start=round(i * step, 2), end=round((i + 1) * step, 2), label=f"SPEAKER_{i % 2:02d}")
        for i in range(count)
    ]
