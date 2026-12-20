"""SQLAlchemy database engine, session factory, and base declarative class."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _build_engine(database_url: str):
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {"connect_timeout": 10}
    engine_options = {
        "connect_args": connect_args,
        "future": True,
        "pool_pre_ping": True,
    }
    if not is_sqlite:
        # Keep the pool conservative for small Railway service plans.
        engine_options.update(
            pool_size=3,
            max_overflow=2,
            pool_timeout=30,
            pool_recycle=1800,
        )

    eng = create_engine(database_url, **engine_options)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
