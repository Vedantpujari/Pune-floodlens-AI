"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Pune FloodLens AI backend."""

    app_name: str = "Pune FloodLens AI"
    app_version: str = "0.1.0-phase1"
    app_env: str = "development"
    log_level: str = "INFO"

    # Defaults to local SQLite for zero-friction dev if PostgreSQL/PostGIS is not running;
    # set DATABASE_URL=postgresql+psycopg://... for PostGIS production/Docker mode.
    database_url: str = "sqlite:///./floodlens_dev.db"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    upload_storage_dir: str = "./storage/uploads"
    max_upload_mb: int = 8

    jwt_secret_key: str = "dev-only-change-me-in-production-floodlens-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    ai_model_onnx_path: str = ""

    overpass_api_url: str = "https://overpass-api.de/api/interpreter"
    osm_user_agent: str = "PuneFloodLensAI/0.1 (civic-tech-prototype)"

    # Wakad, Pimpri-Chinchwad bounding box (south, west, north, east)
    wakad_bbox_south: float = 18.5780
    wakad_bbox_west: float = 73.7350
    wakad_bbox_north: float = 18.6180
    wakad_bbox_east: float = 73.7880

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def data_dir(self) -> Path:
        return Path(__file__).resolve().parents[3] / "data" / "osm"


@lru_cache
def get_settings() -> Settings:
    return Settings()
