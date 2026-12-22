from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.app.config import settings

# Конекција до PostgreSQL (адресата е во .env -> DATABASE_URL)
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

# Фабрика за сесии (една сесија = еден разговор со базата)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Основна класа за сите табели."""
    pass


def get_db():
    """FastAPI dependency: отвора сесија за еден request и ја затвора на крај."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
