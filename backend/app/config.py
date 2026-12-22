from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Поставки што се читаат од .env фајлот."""

    # База
    DATABASE_URL: str

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # MinIO (S3)
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str
    S3_BUCKET: str = "uploads"

    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    # Upload
    ALLOWED_EXTENSIONS: str = "flac,mp3,wav,mp4"
    MAX_UPLOAD_MB: int = 500

    # AI
    STT_MODEL: str = "mock"
    DIARIZATION_MODEL: str = "mock"
    HF_TOKEN: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def allowed_extensions_list(self) -> list[str]:
        return [e.strip().lower() for e in self.ALLOWED_EXTENSIONS.split(",")]


settings = Settings()
