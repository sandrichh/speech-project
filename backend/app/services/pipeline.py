import logging
import os
import tempfile
import threading

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from backend.app.db.database import SessionLocal
from backend.app.db.models import Job, JobSpeaker, JobStatus, Segment
from backend.app.services.audio import AudioValidationError
from backend.app.services.diarization import diarize
from backend.app.services.preprocessing import prepare_audio
from backend.app.services.stt import transcribe
from backend.app.storage import s3

log = logging.getLogger("uvicorn.error")

# Се обработува по еден job во исто време (AI моделите трошат многу RAM и CPU)
_one_at_a_time = threading.Lock()


def run_pipeline(job_id: str) -> None:
    """Цела обработка на еден job. Работи во позадина, со своја сесија кон базата."""
    with _one_at_a_time, SessionLocal() as db:
        # Го презема job-от само ако чека (спречува двојна обработка)
        claimed = db.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == JobStatus.UPLOADED)
            .values(status=JobStatus.PROCESSING, error=None)
        )
        db.commit()
        if claimed.rowcount == 0:
            return

        log.info("Job %s: обработката започна", job_id)
        try:
            _process(db.get(Job, job_id), db)
            log.info("Job %s: готово", job_id)
        except Exception as e:
            log.exception("Job %s: обработката не успеа", job_id)
            db.rollback()
            known = isinstance(e, (AudioValidationError, NotImplementedError))
            message = str(e) if known else "Неочекувана грешка при обработката"
            db.execute(update(Job).where(Job.id == job_id).values(status=JobStatus.FAILED, error=message))
            db.commit()


def _process(job: Job, db: Session) -> None:
    # 1. Подготовка: 16 kHz mono WAV
    prepare_audio(job, db)

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "audio.wav")
        s3.download_file(job.audio_key, wav)
        # 2. Кој зборува кога
        turns = diarize(wav)
        # 3. Текст за секој дел
        texts = transcribe(wav, turns)

    # 4. Запис во базата (старите резултати се бришат ако job-от се обработува повторно)
    db.execute(delete(Segment).where(Segment.job_id == job.id))
    db.execute(delete(JobSpeaker).where(JobSpeaker.job_id == job.id))

    speakers = {label: JobSpeaker(job_id=job.id, label=label) for label in sorted({t.label for t in turns})}
    db.add_all(speakers.values())
    db.flush()  # за да добијат id
    db.add_all(
        Segment(job_id=job.id, job_speaker_id=speakers[t.label].id, start=t.start, end=t.end, text=text)
        for t, text in zip(turns, texts, strict=True)
    )
    job.status = JobStatus.DONE
    db.commit()


def fail_interrupted_jobs() -> None:
    """При старт: job што останал 'processing' бил прекинат со гасење на серверот."""
    with SessionLocal() as db:
        db.execute(
            update(Job)
            .where(Job.status == JobStatus.PROCESSING)
            .values(status=JobStatus.FAILED, error="Обработката беше прекината. Пушти ја повторно.")
        )
        db.commit()
