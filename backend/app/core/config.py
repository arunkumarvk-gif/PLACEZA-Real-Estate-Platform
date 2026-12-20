"""Application configuration loaded safely from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)


def _resolve_sqlite_url(raw_url: str) -> str:
    """Resolve relative SQLite paths consistently inside backend/."""
    prefix = "sqlite:///./"
    if raw_url.startswith(prefix):
        rel_path = raw_url[len(prefix):]
        abs_path = (BACKEND_DIR / rel_path).resolve()
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{abs_path.as_posix()}"
    return raw_url


def _resolve_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to the installed psycopg 3 dialect."""
    raw_url = raw_url.strip()
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return _resolve_sqlite_url(raw_url)


def _resolve_dir(raw_path: str) -> Path:
    """Resolve upload directory outside frontend public folders."""
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = (BACKEND_DIR / candidate).resolve()
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Centralized PLACEZA backend settings."""

    app_name: str = os.getenv("APP_NAME", "PLACEZA")
    app_env: str = os.getenv("APP_ENV", "development").strip().lower()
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
    seed_demo_data: bool = _env_bool("SEED_DEMO_DATA", default=False)
    frontend_origins_raw: str = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    @property
    def frontend_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.frontend_origins_raw.split(",")
            if origin.strip()
        ]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_gemini_configured(self) -> bool:
        return bool(
            self.gemini_api_key
            and self.gemini_api_key != "your_gemini_api_key_here"
        )

    def validate(self) -> None:
        """Fail closed when production settings are unsafe."""
        if self.app_env not in {"development", "test", "production"}:
            raise RuntimeError("APP_ENV must be development, test, or production.")
        if not self.is_production:
            return
        if (
            len(self.jwt_secret_key) < 32
            or self.jwt_secret_key
            == "placeza-dev-only-change-before-production-0192837465"
        ):
            raise RuntimeError(
                "Production requires a unique JWT_SECRET_KEY of at least 32 characters."
            )
        if not self.database_url.startswith("postgresql+psycopg://"):
            raise RuntimeError(
                "Production DATABASE_URL must be a PostgreSQL URL using the psycopg driver."
            )
        if (
            not os.getenv("FRONTEND_ORIGINS")
            or not self.frontend_origins
            or any(
                origin == "*"
                or "localhost" in origin
                or "127.0.0.1" in origin
                for origin in self.frontend_origins
            )
        ):
            raise RuntimeError(
                "Production requires FRONTEND_ORIGINS set to the deployed frontend HTTPS origin(s)."
            )
        if self.seed_demo_data and (
            not os.getenv("DEMO_USER_PASSWORD")
            or len(self.demo_user_password) < 16
            or self.demo_user_password == "PlacezaDemo@2026"
        ):
            raise RuntimeError(
                "When SEED_DEMO_DATA is enabled in production, set a unique DEMO_USER_PASSWORD of at least 16 characters."
            )


settings = Settings()
settings.validate()
