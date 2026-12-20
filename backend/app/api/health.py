"""Health check router verifying backend and configured database status."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, str | bool]:
    """Return service, database, and Gemini availability status honestly."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "service": "placeza-backend",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database_connected": db_ok,
        "gemini_configured": settings.is_gemini_configured,
    }
