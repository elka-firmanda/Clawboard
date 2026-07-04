from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("CLAWBOARD_DB_PATH", str(Path.home() / "clawboard" / "data" / "clawboard.db"))
    upload_dir: str = os.getenv("CLAWBOARD_UPLOAD_DIR", str(Path.home() / "clawboard" / "uploads"))
    username: str = os.getenv("CLAWBOARD_USERNAME", "elka")
    password_hash: str = os.getenv("CLAWBOARD_PASSWORD_HASH", "")
    api_token: str = os.getenv("CLAWBOARD_API_TOKEN", "")
    secret_key: str = os.getenv("CLAWBOARD_SECRET_KEY", "dev-secret-change-me")
    timezone: str = os.getenv("CLAWBOARD_TIMEZONE", "Asia/Jakarta")


def get_settings() -> Settings:
    return Settings()
