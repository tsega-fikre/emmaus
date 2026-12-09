from typing import List, Optional
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator, model_validator


def _resolve_env_files() -> tuple[str, ...]:
    candidates: list[str] = []
    env_override = os.environ.get("ENV_FILE")
    if env_override:
        p = Path(env_override).resolve()
        if p.is_file():
            candidates.append(str(p))

    current_file = Path(__file__).resolve()
    backend_dir = current_file.parent.parent.parent
    project_root = backend_dir.parent

    for base in [project_root, backend_dir, Path.cwd()]:
        env_path = (base / ".env").resolve()
        if env_path.is_file() and str(env_path) not in candidates:
            candidates.append(str(env_path))

    if not candidates:
        return (".env", "../.env")
    return tuple(candidates)


class Settings(BaseSettings):
    PROJECT_NAME: str = "Telegram Expert Question Management Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "replace-with-a-very-secure-random-secret-key-at-least-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ALGORITHM: str = "HS256"

    # Database
    DATABASE_URL: str
    SYNC_DATABASE_URL: str
    TEST_DATABASE_URL: Optional[str] = "sqlite+aiosqlite:///:memory:"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_async_db_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+asyncpg://" + v[len("postgres://"):]
            if v.startswith("postgresql://"):
                return "postgresql+asyncpg://" + v[len("postgresql://"):]
        return v

    @field_validator("SYNC_DATABASE_URL", mode="before")
    @classmethod
    def normalize_sync_db_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+psycopg2://" + v[len("postgres://"):]
            if v.startswith("postgresql://"):
                return "postgresql+psycopg2://" + v[len("postgresql://"):]
            if v.startswith("postgresql+asyncpg://"):
                return "postgresql+psycopg2://" + v[len("postgresql+asyncpg://"):]
        return v

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Telegram
    TELEGRAM_BOT_TOKEN: str = "123456789:placeholder_token"
    WEBHOOK_URL: str = ""
    TELEGRAM_BOT_USERNAME: str = "AmharicExpertBot"
    TELEGRAM_WEBHOOK_URL: Optional[str] = None
    TELEGRAM_WEBHOOK_SECRET: Optional[str] = None
    TELEGRAM_PUBLIC_CHANNEL_ID: Optional[str] = None

    # Dedicated internal bot-to-backend service secret (requires >= 32 characters)
    BOT_SERVICE_SECRET: str

    @field_validator("BOT_SERVICE_SECRET")
    def validate_bot_service_secret(cls, v: str) -> str:
        if not v or len(v.strip()) < 32:
            raise ValueError(
                "BOT_SERVICE_SECRET must be configured with at least 32 characters of high-entropy content"
            )
        return v.strip()

    # Initial Admin Seed
    INITIAL_ADMIN_EMAIL: str = "superadmin@church.et"
    INITIAL_ADMIN_PASSWORD: str
    INITIAL_ADMIN_FULL_NAME: str = "ዋና አስተዳዳሪ"

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:8080",
        "http://localhost:3000",
        "http://localhost:8001",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    def assemble_cors_origins(cls, v):
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """
        Enforces that critical secrets are properly set when ENVIRONMENT=production.

        Uses a model_validator (runs after all fields are resolved) rather than a
        field_validator so that ENVIRONMENT is reliably available regardless of
        whether it was supplied via os.environ, an env_file, or Docker env injection.
        """
        if self.ENVIRONMENT.lower() != "production":
            return self

        errors: list[str] = []

        if (
            not self.SECRET_KEY
            or len(self.SECRET_KEY.strip()) < 32
            or "replace" in self.SECRET_KEY.lower()
            or "placeholder" in self.SECRET_KEY.lower()
        ):
            errors.append(
                "SECRET_KEY must be replaced with a secure random value. "
                "Generate: python3 -c \"import secrets; print(secrets.token_hex(32))\""
            )

        if (
            not self.TELEGRAM_BOT_TOKEN
            or "placeholder" in self.TELEGRAM_BOT_TOKEN.lower()
            or self.TELEGRAM_BOT_TOKEN == "123456789:placeholder_token"
        ):
            errors.append(
                "TELEGRAM_BOT_TOKEN must be set to a valid token from @BotFather."
            )

        if self.DEBUG:
            errors.append(
                "DEBUG must be false in production."
            )

        if (
            len(self.INITIAL_ADMIN_PASSWORD.strip()) < 12
            or "replace" in self.INITIAL_ADMIN_PASSWORD.lower()
            or "placeholder" in self.INITIAL_ADMIN_PASSWORD.lower()
        ):
            errors.append(
                "INITIAL_ADMIN_PASSWORD must be a real password of at least 12 characters."
            )

        if (
            "replace" in self.DATABASE_URL.lower()
            or "placeholder" in self.DATABASE_URL.lower()
            or "postgres_secure_password" in self.DATABASE_URL
        ):
            errors.append("DATABASE_URL must contain the real production database credentials.")

        if (
            "replace" in self.SYNC_DATABASE_URL.lower()
            or "placeholder" in self.SYNC_DATABASE_URL.lower()
            or "postgres_secure_password" in self.SYNC_DATABASE_URL
        ):
            errors.append("SYNC_DATABASE_URL must contain the real production database credentials.")

        if errors:
            raise ValueError(
                "Production configuration errors — fix these in .env.production before deploying:\n"
                + "\n".join(f"  • {e}" for e in errors)
            )

        return self

    model_config = SettingsConfigDict(
        env_file=_resolve_env_files(),
        case_sensitive=True,
        extra="allow",
    )


settings = Settings()
