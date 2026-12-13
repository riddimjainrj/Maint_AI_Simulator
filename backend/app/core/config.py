"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app import __version__

# backend/app/core/config.py -> repository root is three levels above ``app``.
_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime configuration.

    Every field can be set through an environment variable of the same name
    (case-insensitive), e.g. ``DATABASE_URL`` or ``LOG_LEVEL``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MaintAI API"
    app_version: str = __version__
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_json: bool = True

    database_url: str = "postgresql+psycopg://maintai:maintai@localhost:5432/maintai"
    database_echo: bool = False

    # Root of the datasets folder (raw/, processed/, sample/). Defaults to the repository's
    # data/ folder; set DATA_DIR in Docker or when the backend runs from elsewhere.
    data_dir: Path = _REPO_ROOT / "data"
    # Trained model bundles exported for serving (git-ignored).
    models_dir: Path = _REPO_ROOT / "models"
    # MLflow tracking store. A local SQLite file keeps experiments and the model registry
    # without running a server; point it at an MLflow server URL to share runs.
    mlflow_tracking_uri: str = f"sqlite:///{_REPO_ROOT / 'mlruns' / 'mlflow.db'}"
    mlflow_artifact_root: Path = _REPO_ROOT / "mlruns" / "artifacts"
    # Largest CSV accepted by the upload endpoint, in megabytes.
    max_upload_mb: int = Field(default=50, ge=1)

    # Prototype markers for the AssetCare gearbox stream. These are not
    # certified operating limits; override them for the target equipment.
    telemetry_axial_threshold: float = Field(default=7.0, gt=0)
    telemetry_vertical_threshold: float = Field(default=7.0, gt=0)
    telemetry_horizontal_threshold: float = Field(default=7.0, gt=0)
    telemetry_temperature_threshold: float = Field(default=80.0, gt=0)

    # Optional OpenAI-compatible chat endpoint. With no key, the assistant stays retrieval-only.
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = ""
    llm_model: str = ""

    # Comma-separated list in the environment, e.g. "http://localhost:5173,http://127.0.0.1:5173"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: object) -> object:
        # Render Postgres provides a postgresql:// URL. The project installs psycopg 3,
        # so normalize provider URLs to its SQLAlchemy dialect before creating the engine.
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://"):
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @property
    def telemetry_thresholds(self) -> dict[str, float]:
        return {
            "axial": self.telemetry_axial_threshold,
            "vertical": self.telemetry_vertical_threshold,
            "horizontal": self.telemetry_horizontal_threshold,
            "temperature": self.telemetry_temperature_threshold,
        }


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance (use ``get_settings.cache_clear()`` in tests)."""
    return Settings()
