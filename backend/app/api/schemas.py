from datetime import datetime

from pydantic import BaseModel, ConfigDict

from backend.app.db.models import JobStatus


class JobOut(BaseModel):
    id: str
    original_filename: str
    file_format: str
    duration_sec: float | None
    status: JobStatus
    audio_ready: bool
    error: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SegmentOut(BaseModel):
    start: float
    end: float
    speaker: str        # SPEAKER_00 (од фаза 8: вистинско име ако е внесено)
    text: str


class TranscriptOut(BaseModel):
    job_id: str
    speakers: list[str]
    segments: list[SegmentOut]
