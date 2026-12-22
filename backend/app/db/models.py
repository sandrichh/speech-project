import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON, Boolean, DateTime, Enum, Float, ForeignKey, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.database import Base


class JobStatus(str, enum.Enum):
    UPLOADED = "uploaded"        # фајлот е прикачен
    PROCESSING = "processing"    # AI пајплајнот работи
    DONE = "done"                # готово
    FAILED = "failed"            # грешка


# ---------------------------------------------------------------
# 1. Корисник
# ---------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    jobs: Mapped[list["Job"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    speakers: Mapped[list["Speaker"]] = relationship(back_populates="user", cascade="all, delete-orphan")


# ---------------------------------------------------------------
# 2. Job = едно прикачено аудио/видео и неговата обработка
# ---------------------------------------------------------------
class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    original_filename: Mapped[str] = mapped_column(String(255))
    file_format: Mapped[str] = mapped_column(String(10))           # flac / mp3 / wav / mp4
    storage_key: Mapped[str] = mapped_column(String(500))          # патека во S3
    audio_key: Mapped[str | None] = mapped_column(String(500))     # подготвено 16 kHz WAV во S3
    file_hash: Mapped[str | None] = mapped_column(String(64), index=True)  # за cache
    duration_sec: Mapped[float | None] = mapped_column(Float)

    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.UPLOADED)
    error: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)              # LiteLLM (подоцна)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="jobs")
    job_speakers: Mapped[list["JobSpeaker"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    segments: Mapped[list["Segment"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="Segment.start"
    )

    @property
    def audio_ready(self) -> bool:
        """Дали е подготвено 16 kHz аудио (не е колона во базата)."""
        return self.audio_key is not None


# ---------------------------------------------------------------
# 3. Speaker = ГЛОБАЛЕН говорник на корисникот (Марко низ сите видеа)
# ---------------------------------------------------------------
class Speaker(Base):
    __tablename__ = "speakers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    embedding: Mapped[list[float] | None] = mapped_column(JSON)    # просечен глас (TitaNet)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="speakers")
    appearances: Mapped[list["JobSpeaker"]] = relationship(back_populates="speaker")


# ---------------------------------------------------------------
# 4. JobSpeaker = говорник во ЕДНО видео (SPEAKER_00 -> Марко)
# ---------------------------------------------------------------
class JobSpeaker(Base):
    __tablename__ = "job_speakers"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(20))                 # SPEAKER_00 (од PyAnnote)
    speaker_id: Mapped[int | None] = mapped_column(ForeignKey("speakers.id", ondelete="SET NULL"))
    embedding: Mapped[list[float] | None] = mapped_column(JSON)    # гласот во ова видео
    similarity: Mapped[float | None] = mapped_column(Float)        # сличност со глобалниот говорник
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)  # рачна потврда од корисникот

    job: Mapped["Job"] = relationship(back_populates="job_speakers")
    speaker: Mapped["Speaker | None"] = relationship(back_populates="appearances")
    segments: Mapped[list["Segment"]] = relationship(back_populates="job_speaker")


# ---------------------------------------------------------------
# 5. Segment = еден ред од транскриптот (време + говорник + текст)
# ---------------------------------------------------------------
class Segment(Base):
    __tablename__ = "segments"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    job_speaker_id: Mapped[int | None] = mapped_column(ForeignKey("job_speakers.id", ondelete="SET NULL"))
    start: Mapped[float] = mapped_column(Float)                    # секунди
    end: Mapped[float] = mapped_column(Float)
    text: Mapped[str] = mapped_column(Text, default="")

    job: Mapped["Job"] = relationship(back_populates="segments")
    job_speaker: Mapped["JobSpeaker | None"] = relationship(back_populates="segments")
