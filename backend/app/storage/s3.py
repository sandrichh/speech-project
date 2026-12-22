import logging

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from backend.app.config import settings

log = logging.getLogger(__name__)

# Клиент за S3 (SeaweedFS локално, а може и вистински AWS S3 – само се менува .env)
_s3 = boto3.client(
    "s3",
    endpoint_url=settings.S3_ENDPOINT,
    aws_access_key_id=settings.S3_ACCESS_KEY,
    aws_secret_access_key=settings.S3_SECRET_KEY,
    region_name="us-east-1",
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "path"},
        # SeaweedFS не ги сака новите checksum заглавија на boto3
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
    ),
)

BUCKET = settings.S3_BUCKET


def ensure_bucket() -> None:
    """Го креира bucket-от ако не постои (се повикува при старт на апликацијата)."""
    try:
        _s3.head_bucket(Bucket=BUCKET)
    except ClientError:
        _s3.create_bucket(Bucket=BUCKET)
        log.info("Креиран S3 bucket: %s", BUCKET)


def upload_file(local_path: str, key: str, content_type: str | None = None) -> None:
    """Прикачува локален фајл во S3 под даден клуч (патека)."""
    extra = {"ContentType": content_type} if content_type else None
    _s3.upload_file(local_path, BUCKET, key, ExtraArgs=extra)


def download_file(key: str, local_path: str) -> None:
    """Симнува фајл од S3 на локален диск."""
    _s3.download_file(BUCKET, key, local_path)


def delete_prefix(prefix: str) -> None:
    """Ги брише сите фајлови под дадена патека (на пр. сите фајлови на еден job)."""
    resp = _s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    for obj in resp.get("Contents", []):
        _s3.delete_object(Bucket=BUCKET, Key=obj["Key"])


def presigned_url(key: str, expires: int = 3600) -> str:
    """Привремен линк за преземање/слушање на фајлот (за аудио плеерот)."""
    return _s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=expires
    )


def open_stream(key: str):
    """Го чита фајлот дел по дел (за да не се вчита цел во RAM)."""
    return _s3.get_object(Bucket=BUCKET, Key=key)["Body"].iter_chunks(1024 * 1024)
