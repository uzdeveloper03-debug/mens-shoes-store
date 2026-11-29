from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str = ""
    owner_telegram_id: int | None = None
    database_url: str = "postgresql+psycopg://store:store@localhost:5432/mens_shoes"
    webapp_url: str = ""
    api_public_url: str = "https://mens-shoes-store.onrender.com"
    tolovgo_api_key: str = ""
    tolovgo_webhook_secret: str = ""
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""
    telegram_init_data_max_age_seconds: int = 86400
    api_cors_origins: str = "http://localhost:5173"
    upload_dir: Path = Path(__file__).resolve().parents[1] / "uploads"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("upload_dir", mode="before")
    @classmethod
    def resolve_upload_dir(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[2] / path
        return path.resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
