"""Application configuration loaded safely from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

# Load .env from project root first, then backend/ if present (without overriding OS env).
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)


def _resolve_sqlite_url(raw_url: str) -> str:
    """Resolve relative sqlite:///./ paths consistently inside backend/."""
    prefix = "sqlite:///./"
    if raw_url.startswith(prefix):
        rel_path = raw_url[len(prefix) :]
        abs_path = (BACKEND_DIR / rel_path).resolve()
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{abs_path.as_posix()}"
    return raw_url


def _resolve_dir(raw_path: str) -> Path:
    """Resolve upload directory outside frontend public folders."""
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = (BACKEND_DIR / candidate).resolve()
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate

def _resolve_database_url(raw_url: str) -> str:
    """Normalize Railway PostgreSQL URLs for psycopg 3."""
    raw_url = raw_url.strip()

    if raw_url.startswith("postgres://"):
        return raw_url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1,
        )

    if raw_url.startswith("postgresql://"):
        return raw_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    return _resolve_sqlite_url(raw_url)
@dataclass(frozen=True)
class Settings:
    """Centralized PLACEZA backend settings."""
    seed_demo_data: bool = (
    os.getenv("SEED_DEMO_DATA", "false").lower() == "true"
    )

    app_name: str = os.getenv("APP_NAME", "PLACEZA")
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = _resolve_database_url(
    os.getenv("DATABASE_URL", "sqlite:///./data/placeza.db")
    )
    jwt_secret_key: str = os.getenv(
        "JWT_SECRET_KEY",
        "placeza-dev-only-change-before-production-0192837465",
    )
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720")
    )
    upload_dir: Path = _resolve_dir(os.getenv("UPLOAD_DIR", "./private_uploads"))
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    demo_user_password: str = os.getenv("DEMO_USER_PASSWORD", "PlacezaDemo@2026")
    frontend_origins_raw: str = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    @property
    def frontend_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.frontend_origins_raw.split(",")
            if origin.strip()
        ]

    @property
    def is_gemini_configured(self) -> bool:
        return bool(
            self.gemini_api_key
            and self.gemini_api_key != "your_gemini_api_key_here"
        )


settings = Settings()
