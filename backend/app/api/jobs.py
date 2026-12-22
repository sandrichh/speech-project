import hashlib
import logging
import os
import tempfile
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.schemas import JobOut, SegmentOut, TranscriptOut
from backend.app.auth.dependencies import get_current_user
from backend.app.config import settings
from backend.app.db.database import get_db
from backend.app.db.models import Job, JobStatus, User
from backend.app.services.audio import AudioValidationError, probe
from backend.app.services.pipeline import run_pipeline
from backend.app.storage import s3

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/jobs", tags=["Jobs"])

CHUNK = 1024 * 1024  # 1 MB


def _get_own_job(job_id: str, user: User, db: Session) -> Job:
    """Го враќа job-от само ако му припаѓа на најавениот корисник."""
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=404, detail="Job не е пронајден")
    return job


@router.post("/upload", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def upload(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Прикачува аудио/видео (FLAC, MP3, WAV, MP4) и креира нов Job."""
    # 1. Проверка на екстензија
    filename = file.filename or "upload"
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    if ext not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400,
            detail=f"Форматот .{ext} не е дозволен. Дозволени: {', '.join(settings.allowed_extensions_list)}",
        )

    # 2. Зачувување во привремен фајл + проверка на големина + hash (за cache подоцна)
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    sha = hashlib.sha256()
    size = 0
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}")
    try:
        while chunk := await file.read(CHUNK):
            size += len(chunk)
            if size > max_bytes:
                raise HTTPException(status_code=413, detail=f"Фајлот е поголем од {settings.MAX_UPLOAD_MB} MB")
            sha.update(chunk)
            tmp.write(chunk)
        tmp.close()

        if size == 0:
            raise HTTPException(status_code=400, detail="Фајлот е празен")

        # 3. Проверка на содржина со ffprobe (дали навистина има аудио)
        try:
            info = probe(tmp.name)
        except AudioValidationError as e:
            raise HTTPException(status_code=400, detail=str(e))
        if not info["has_audio"]:
            raise HTTPException(status_code=400, detail="Фајлот нема аудио запис")

        # 4. Прикачување во S3
        job_id = str(uuid.uuid4())
        key = f"users/{user.id}/jobs/{job_id}/original.{ext}"
        try:
            s3.upload_file(tmp.name, key, content_type=file.content_type)
        except Exception:
            log.exception("S3 upload не успеа")  # вистинската причина се гледа во терминалот
            raise HTTPException(status_code=503, detail="Storage (S3) не е достапен. Дали работи Docker?")
    finally:
        tmp.close()
        if os.path.exists(tmp.name):
            os.remove(tmp.name)

    # 5. Запис во базата
    job = Job(
        id=job_id,
        user_id=user.id,
        original_filename=filename,
        file_format=ext,
        storage_key=key,
        file_hash=sha.hexdigest(),
        duration_sec=round(info["duration"], 2),
        status=JobStatus.UPLOADED,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # 6. Обработката почнува во позадина, корисникот не чека
    background.add_task(run_pipeline, job.id)
    return job


@router.get("", response_model=list[JobOut])
def list_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Сите jobs на најавениот корисник (најновите прво)."""
    return db.scalars(
        select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc())
    ).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Детали и статус на еден job."""
    return _get_own_job(job_id, user, db)


@router.post("/{job_id}/process", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def process(
    job_id: str,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повторна обработка (по грешка или по промена на модел). По upload оди автоматски."""
    job = _get_own_job(job_id, user, db)
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Обработката е во тек")
    job.status = JobStatus.UPLOADED
    job.error = None
    db.commit()
    db.refresh(job)
    background.add_task(run_pipeline, job.id)
    return job


@router.get("/{job_id}/transcript", response_model=TranscriptOut)
def get_transcript(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Транскрипт: време + говорник + текст."""
    job = _get_own_job(job_id, user, db)
    if job.status != JobStatus.DONE:
        raise HTTPException(status_code=409, detail=f"Транскриптот не е готов (статус: {job.status.value})")
    labels = {js.id: js.label for js in job.job_speakers}
    return TranscriptOut(
        job_id=job.id,
        speakers=sorted(labels.values()),
        segments=[
            SegmentOut(start=s.start, end=s.end, speaker=labels.get(s.job_speaker_id, "?"), text=s.text)
            for s in job.segments
        ],
    )


@router.get("/{job_id}/audio", response_class=StreamingResponse)
def get_audio(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Го враќа подготвеното WAV аудио (за слушање во frontend-от)."""
    job = _get_own_job(job_id, user, db)
    if not job.audio_key:
        raise HTTPException(status_code=409, detail="Аудиото уште не е подготвено")
    # "attachment" -> Swagger прикажува линк "Download file" (неговиот плеер не го праќа токенот)
    return StreamingResponse(
        s3.open_stream(job.audio_key),
        media_type="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="audio_{job.id[:8]}.wav"'},
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Го брише job-от и сите негови фајлови од S3."""
    job = _get_own_job(job_id, user, db)
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Обработката е во тек, почекај да заврши")
    s3.delete_prefix(f"users/{user.id}/jobs/{job.id}/")
    db.delete(job)
    db.commit()
