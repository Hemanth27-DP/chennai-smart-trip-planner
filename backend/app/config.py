from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parent.parent
DEV_SECRET = "dev-only-secret-not-for-production-use"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND.parent / ".env", extra="ignore", env_ignore_empty=True)

    app_env: str = "dev"
    database_url: str = f"sqlite:///{BACKEND / 'var' / 'app.db'}"
    jwt_secret: str = DEV_SECRET
    jwt_ttl_hours: int = 24
    cors_origins: str = "http://localhost:5173"

    google_maps_server_key: str = ""
    google_maps_browser_key: str = ""
    places_cache_ttl_hours: int = 24
    routes_cache_ttl_hours: int = 24

    feature_video_listen: bool = True
    azure_speech_key: str = ""
    azure_speech_region: str = ""
    azure_storage_connection_string: str = ""
    azure_storage_container: str = "place-audio"
    audio_dir: str = str(BACKEND / "var" / "audio")

    email_reminders_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    @model_validator(mode="after")
    def _prod_needs_a_real_secret(self):
        if self.app_env == "prod" and (self.jwt_secret == DEV_SECRET or len(self.jwt_secret) < 32):
            raise ValueError("Set JWT_SECRET to 32 or more random characters when APP_ENV=prod")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
