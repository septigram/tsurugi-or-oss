"""Application configuration from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env")


@dataclass
class Settings:
    tsurugi_endpoint: str = "tcp://127.0.0.1:12345"
    tsurugi_user: str = "tsurugi"
    tsurugi_password: str = ""
    default_max_time_seconds: int = 30
    cors_origins: list[str] | None = None

    @classmethod
    def from_env(cls) -> Settings:
        origins = os.getenv("CORS_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080")
        return cls(
            tsurugi_endpoint=os.getenv("TSURUGI_ENDPOINT", "tcp://127.0.0.1:12345"),
            tsurugi_user=os.getenv("TSURUGI_USER", "tsurugi"),
            tsurugi_password=os.getenv("TSURUGI_PASSWORD", ""),
            default_max_time_seconds=int(os.getenv("DEFAULT_MAX_TIME_SECONDS", "30")),
            cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        )


settings = Settings.from_env()
