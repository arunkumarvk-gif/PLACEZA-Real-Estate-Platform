"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient."""

from collections.abc import Generator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api import documents as documents_api  # noqa: E402
from app.core import config as app_config  # noqa: E402
from app.db.database import Base, get_db  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.main import create_app  # noqa: E402


@asynccontextmanager
async def _noop_lifespan():
    yield


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Create a fresh isolated SQLite DB, upload dir, and TestClient per test function."""
    db_file = tmp_path / "test_placeza.db"
    upload_dir = tmp_path / "private_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    patched_settings = replace(app_config.settings, upload_dir=upload_dir)
    monkeypatch.setattr(app_config, "settings", patched_settings)
    monkeypatch.setattr(documents_api, "settings", patched_settings)

    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _pragma(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=test_engine)
    with TestingSessionLocal() as seed_session:
        init_db(db=seed_session, seed=True)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Ensure lifespan doesn't touch production DB file during test
    app.router.lifespan_context = lambda _app: _noop_lifespan()

    with TestClient(app) as client:
        yield client, TestingSessionLocal
