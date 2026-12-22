import json
import subprocess


class AudioValidationError(Exception):
    """Фајлот не е валидно аудио/видео."""


def probe(path: str) -> dict:
    """
    Со ffprobe проверува што има во фајлот.
    Враќа: {"duration": секунди, "has_audio": bool, "has_video": bool}
    """
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=codec_type",
        "-of", "json", path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise AudioValidationError("ffprobe не е инсталиран (дел од ffmpeg)")

    if result.returncode != 0:
        raise AudioValidationError("Фајлот не може да се прочита како аудио/видео")

    info = json.loads(result.stdout or "{}")
    types = {s.get("codec_type") for s in info.get("streams", [])}
    duration = float(info.get("format", {}).get("duration") or 0)

    return {"duration": duration, "has_audio": "audio" in types, "has_video": "video" in types}


# Формат што го очекуваат сите AI модели (PyAnnote, TitaNet, Whisper, Moonshine)
SAMPLE_RATE = 16000


def to_wav_16k(src: str, dst: str) -> None:
    """
    Од било кое аудио/видео прави WAV: 16 kHz, mono, 16-bit, изедначена гласност.
    """
    cmd = [
        "ffmpeg", "-y", "-nostdin", "-v", "error",
        "-i", src,
        "-map", "0:a:0",                       # само првата аудио патека (без видео)
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",  # нормализација на гласноста
        "-ac", "1",                            # mono
        "-ar", str(SAMPLE_RATE),               # 16 kHz
        "-c:a", "pcm_s16le",                   # 16-bit PCM
        "-f", "wav", dst,
    ]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800
        )
    except FileNotFoundError:
        raise AudioValidationError("ffmpeg не е инсталиран")
    except subprocess.TimeoutExpired:
        raise AudioValidationError("Конверзијата траеше предолго")

    if result.returncode != 0:
        raise AudioValidationError(f"ffmpeg грешка: {result.stderr.strip()[-300:]}")
