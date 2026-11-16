from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    KumbhFlow AI Core Configuration.
    Loads settings from environment variables and .env file.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "KumbhFlow AI v2.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # PostgreSQL with PostGIS extension (AsyncPG driver)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/kumbhflow_db"

    # In-memory fast state store (Upstash Redis or self-hosted Redis)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Spatial & Crowd Density Thresholds
    DEFAULT_SRID: int = 4326  # WGS 84 (GPS Latitude/Longitude)
    SAFE_DENSITY_THRESHOLD_PSM: float = 2.0      # Green: <= 2.0 persons/m^2
    CRITICAL_DENSITY_THRESHOLD_PSM: float = 4.0  # Red/Stampede risk: >= 4.0 persons/m^2

    # Database Pool Settings
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_async_db_connection(cls, v: Optional[str]) -> str:
        """
        Ensure the DATABASE_URL uses the asyncpg driver.
        Converts standard postgres:// or postgresql:// (from Neon/Supabase) to postgresql+asyncpg://.
        """
        if not v:
            return "postgresql+asyncpg://postgres:postgres@localhost:5432/kumbhflow_db"
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        if v.startswith("postgresql://") and not v.startswith("postgresql+asyncpg://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v


settings = Settings()
