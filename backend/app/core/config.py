"""Application settings loaded from environment variables (.env)."""
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/


class Settings(BaseSettings):
    """Centralized, environment-based configuration (12-factor)."""

    # App
    APP_NAME: str = "Pahadnama AI Studio"
    APP_ENV: str = "development"
    DEBUG: bool = False
    ALLOW_REGISTRATION: bool = False
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    DATABASE_URL: str = Field(repr=False)

    # Media & AI credentials stay server-side (never exposed to frontend).
    PEXELS_API_KEY: str = Field("", repr=False)
    PIXABAY_API_KEY: str = Field("", repr=False)
    GEMINI_API_KEY: str = Field("", repr=False)
    OPENROUTER_API_KEY: str = Field("", repr=False)
    GROQ_API_KEY: str = Field("", repr=False)
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENROUTER_MODEL: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    ALLOW_PAID_APIS: bool = False
    AI_FREE_MINUTE_LIMIT: int = 5
    AI_FREE_DAILY_LIMIT: int = 30

    GOOGLE_TTS_ADC: bool = False
    AZURE_SPEECH_KEY: str = Field("", repr=False)
    AZURE_SPEECH_REGION: str = ""
    SARVAM_API_KEY: str = Field("", repr=False)
    TTS_PROVIDER: str = "google"
    TTS_HI_VOICE: str = ""
    TTS_EN_VOICE: str = ""
    TTS_COMMERCIAL_VOICES: str = ""
    TTS_RIGHTS_REFERENCE: str = ""
    MEDIA_ROOT: Path = BASE_DIR / "uploads"
    FFMPEG_PATH: str = ""
    SUBTITLE_FONT: str = "Nirmala UI"

    META_APP_ID: str = ""
    META_APP_SECRET: str = Field("",repr=False)
    META_GRAPH_VERSION: str = ""
    META_REDIRECT_URI: str = ""
    META_REVIEW_CONFIRMED: bool = False
    OFFLINE_VOICE_RIGHTS: str = ""

    # Pagination
    PAGE_SIZE_DEFAULT: int = 20
    PAGE_SIZE_MAX: int = 100

    # Security
    AI_ENCRYPTION_KEY: str = Field(repr=False)
    SECRET_KEY: str = Field(min_length=43, repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    TOKEN_VERSION: int = 0  # bump to invalidate every issued access token
    ARGON2_TIME_COST: int = 3
    ARGON2_MEMORY_KIB: int = 65536
    ARGON2_PARALLELISM: int = 2

    # Login/register rate limiting (per client IP)
    AUTH_RATE_LIMIT_ATTEMPTS: int = 5
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 300

    @field_validator("APP_ENV")
    @classmethod
    def _validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"APP_ENV must be one of {allowed}")
        return v

    @model_validator(mode="after")
    def validate_security(self):
        Fernet(self.AI_ENCRYPTION_KEY)
        if self.AI_ENCRYPTION_KEY == self.SECRET_KEY:
            raise ValueError("Use separate signing and encryption keys.")
        if not self.cors_origins or any("*" in o for o in self.cors_origins):
            raise ValueError("Explicit web origins are required.")
        url = make_url(self.DATABASE_URL)
        if url.drivername != "postgresql+psycopg" or not url.username or not url.password:
            raise ValueError("Configure a PostgreSQL login.")
        if url.host not in {"localhost","127.0.0.1","::1"} and url.query.get("sslmode") != "verify-full":
            raise ValueError("Remote PostgreSQL requires sslmode=verify-full.")
        if self.APP_ENV != "development" and (self.DEBUG or any(not o.startswith("https://") for o in self.cors_origins)):
            raise ValueError("Staging and production require HTTPS origins and debug off.")
        return self

    def has_env_ai_key(self, provider: str) -> bool:
        return bool(
            {
                "gemini": self.GEMINI_API_KEY,
                "openrouter": self.OPENROUTER_API_KEY,
                "groq": self.GROQ_API_KEY,
            }
            .get(provider, "")
            .strip()
        )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        hide_input_in_errors=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
