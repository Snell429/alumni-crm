from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5, **({'prepare_threshold': None} if settings.vercel else {})},
    **({'poolclass': NullPool} if settings.vercel else {}),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
