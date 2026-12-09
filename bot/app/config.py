import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


def _resolve_env_files() -> tuple[str, ...]:
    candidates: list[str] = []
    env_override = os.environ.get("ENV_FILE")
    if env_override:
        p = Path(env_override).resolve()
        if p.is_file():
            candidates.append(str(p))

    current_file = Path(__file__).resolve()
    bot_dir = current_file.parent.parent.parent
    project_root = bot_dir.parent

    for base in [project_root, bot_dir, Path.cwd()]:
        env_path = (base / ".env").resolve()
        if env_path.is_file() and str(env_path) not in candidates:
            candidates.append(str(env_path))

    if not candidates:
        return (".env", "../.env")
    return tuple(candidates)


class BotSettings(BaseSettings):
    TELEGRAM_BOT_TOKEN: str = "123456789:placeholder_token"
    BACKEND_API_URL: str = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}/api/v1"
    POLLING_MODE: bool = True
    WEBHOOK_URL: str = ""
    WEBHOOK_PATH: str = "/webhook"
    BOT_SERVICE_SECRET: str

    @field_validator("BOT_SERVICE_SECRET")
    def validate_bot_service_secret(cls, v: str) -> str:
        if not v or len(v.strip()) < 32:
            raise ValueError(
                "BOT_SERVICE_SECRET must be configured with at least 32 characters of high-entropy content"
            )
        return v.strip()

    model_config = SettingsConfigDict(
        env_file=_resolve_env_files(),
        extra="allow",
    )


bot_settings = BotSettings()

