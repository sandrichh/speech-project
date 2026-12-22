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
