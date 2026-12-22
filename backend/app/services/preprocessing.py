import os
import tempfile

from sqlalchemy.orm import Session

from backend.app.db.models import Job
from backend.app.services.audio import to_wav_16k
from backend.app.storage import s3


def prepare_audio(job: Job, db: Session) -> None:
    """
    Чекор 1 од пајплајнот: original.* (S3) -> ffmpeg -> audio.wav (S3).
    Ако аудиото е веќе подготвено, не прави ништо.
    """
    if job.audio_key:
        return

    # Привремената папка сама се брише на крај, и кога има грешка
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, f"original.{job.file_format}")
        dst = os.path.join(tmp, "audio.wav")

        s3.download_file(job.storage_key, src)
        to_wav_16k(src, dst)

        key = f"users/{job.user_id}/jobs/{job.id}/audio.wav"
        s3.upload_file(dst, key, content_type="audio/wav")

    job.audio_key = key
    db.commit()
    db.refresh(job)
