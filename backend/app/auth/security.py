from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from backend.app.config import settings


# ---------- Лозинки (bcrypt) ----------
def hash_password(password: str) -> str:
    """Ја хешира лозинката. Во базата НИКОГАШ не се чува обична лозинка."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Проверува дали внесената лозинка одговара на хешот од базата."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# ---------- JWT токени ----------
def create_access_token(user_id: int) -> str:
    """Креира JWT токен што важи JWT_EXPIRE_MINUTES минути."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> int | None:
    """Го чита токенот и го враќа user_id. Ако е невалиден или истечен -> None."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        return None
