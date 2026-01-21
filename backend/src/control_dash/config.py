"""Configuration settings for the Control Eval Dashboard."""

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


def find_env_file() -> Optional[Path]:
    """Search for .env file in current and parent directories."""
    current = Path.cwd()
    for parent in [current, *current.parents]:
        env_path = parent / ".env"
        if env_path.exists():
            return env_path
        # Stop at home directory
        if parent == Path.home():
            break
    return None


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # CloudSQL Configuration
    database_url: Optional[str] = None  # postgresql://user:pass@host:5432/dbname
    db_pool_min: int = 1
    db_pool_max: int = 10

    # GCS Configuration
    gcs_project_id: Optional[str] = None
    gcs_bucket_name: Optional[str] = None
    gcs_screenshots_bucket: Optional[str] = None  # Separate bucket for screenshots

    # Pub/Sub Configuration
    pubsub_project_id: Optional[str] = None
    pubsub_subscription_id: Optional[str] = None
    pubsub_verify_token: Optional[str] = None

    # Service Account (optional - defaults to ADC)
    google_application_credentials: Optional[str] = None

    # Ingestion settings
    temp_download_dir: str = "/tmp/eval_downloads"
    max_file_size_mb: int = 500

    # Anthropic API for inference
    anthropic_api_key: Optional[str] = None


settings = Settings()
