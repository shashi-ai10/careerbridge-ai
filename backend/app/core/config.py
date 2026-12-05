"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CareerBridge"
    APP_ENV: str = "development"
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    JWT_SECRET_KEY: str = "dev-only-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    DATABASE_URL: str = "sqlite:///./data/careerbridge.db"

    # Supabase Storage (Private Bucket for Production Persistence)
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "careerbridge-uploads"

    # Nexus AI Configuration (Mandatory Exclusive Gateway)
    AI_PROVIDER_MODE: Literal["nexus", "auto", "mock"] = "nexus"
    NEXUS_API_KEY: str = ""
    NEXUS_BASE_URL: str = "https://nexusapi.navigatelabs.ai"
    NEXUS_COMPLETIONS_PATH: str = "/v1/chat/completions"
    NEXUS_TRANSCRIPTIONS_PATH: str = "/v1/audio/transcriptions"
    NEXUS_TTS_PATH: str = "/v1/audio/speech"
    NEXUS_MODEL_TEXT: str = "nova-micro"
    NEXUS_MODEL_TEXT_FALLBACK: str = "nova-micro"
    NEXUS_MODEL_VISION: str = "gpt-5.6-luna"
    NEXUS_MODEL_VISION_FALLBACK: str = "claude-haiku-5-5"
    NEXUS_MODEL_TRANSCRIBE: str = "whisper-1"
    NEXUS_MODEL_TTS: str = "polly-standard"
    NEXUS_TIMEOUT_SECONDS: int = 60
    NEXUS_MAX_RETRIES: int = 3

    MAX_UPLOAD_SIZE_MB: int = 25
    UPLOAD_DIR: str = "./data/uploads"
    EXPORT_DIR: str = "./data/exports"
    REFERENCE_DATA_DIR: str = "./data/reference"

    GITHUB_TOKEN: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def nexus_is_configured(self) -> bool:
        return bool(self.NEXUS_API_KEY.strip() and self.NEXUS_BASE_URL.strip())

    @staticmethod
    def _resolve_writable_dir(configured: str, fallback_subdir: str) -> Path:
        """Resolve a writable directory, falling back to system temp on read-only filesystems."""
        if os.getenv("VERCEL"):
            p = Path(tempfile.gettempdir()) / "careerbridge" / fallback_subdir
            p.mkdir(parents=True, exist_ok=True)
            return p
        p = Path(configured)
        if not p.is_absolute():
            p = ROOT_DIR / p
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p
        except OSError:
            fallback = Path(tempfile.gettempdir()) / "careerbridge" / fallback_subdir
            fallback.mkdir(parents=True, exist_ok=True)
            return fallback

    @property
    def upload_path(self) -> Path:
        return self._resolve_writable_dir(self.UPLOAD_DIR, "uploads")

    @property
    def export_path(self) -> Path:
        return self._resolve_writable_dir(self.EXPORT_DIR, "exports")

    @property
    def reference_path(self) -> Path:
        return self._resolve_writable_dir(self.REFERENCE_DATA_DIR, "reference")

    @property
    def resolved_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("sqlite:///./"):
            rel = url.replace("sqlite:///./", "")
            abs_db = (ROOT_DIR / rel).resolve()
            abs_db.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_db.as_posix()}"
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
