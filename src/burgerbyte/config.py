"""Configuration and environment loading for BurgerByte."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_DATABASE_URL = "sqlite:///shop.db"
DEFAULT_SUPPORT_USERNAME = "@support_user"


def load_env_file(env_path: str | Path = ".env") -> None:
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    path = Path(env_path)
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def get_bot_token() -> str:
    """Return the Telegram bot token from environment variables or .env."""
    load_env_file()
    token = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Add BOT_TOKEN=<your_token> to a local .env file or environment."
        )
    return token


def get_database_url() -> str:
    """Return the configured SQLAlchemy database URL."""
    load_env_file()
    return os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL


def get_support_username() -> str:
    """Return the configured Telegram support handle."""
    load_env_file()
    return os.getenv("SUPPORT_USERNAME") or DEFAULT_SUPPORT_USERNAME
