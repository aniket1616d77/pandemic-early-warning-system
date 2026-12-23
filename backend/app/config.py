"""Application settings loaded from environment variables / .env (never hard-coded)."""
from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "AI-Based Pandemic Early Warning System"
    app_version: str = "1.0.0"

    database_url: str = Field(default=f"sqlite:///{(PROJECT_ROOT / 'pews.db').as_posix()}")
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    max_upload_mb: int = 10
    alert_high_threshold: float = 0.60
    alert_moderate_threshold: float = 0.30

    # Bundled offline data
    sample_csv: Path = PROJECT_ROOT / "sample_data" / "synthetic_surveillance_sample.csv"
    # Auto-load demo data + train model on first start when the DB is empty
    auto_seed: bool = True

    @field_validator("database_url")
    @classmethod
    def _anchor_sqlite_path(cls, v: str) -> str:
        """A relative SQLite path (e.g. sqlite:///./pews.db) is resolved against the project root,
        so the same database is used no matter which folder the server is started from."""
        prefix = "sqlite:///"
        if v.startswith(prefix):
            raw = v[len(prefix):]
            if raw and raw != ":memory:" and not raw.startswith(":") and not Path(raw).is_absolute():
                return prefix + (PROJECT_ROOT / raw).resolve().as_posix()
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def redacted_database_url(self) -> str:
        """Database URL with any password removed (safe to show in the UI)."""
        url = self.database_url
        if "@" in url and "://" in url:
            scheme, rest = url.split("://", 1)
            creds, host = rest.rsplit("@", 1)
            user = creds.split(":", 1)[0]
            return f"{scheme}://{user}:***@{host}"
        return url


settings = Settings()
