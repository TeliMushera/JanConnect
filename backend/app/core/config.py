from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str = "development-only-change-before-production"
    CHANNEL_ENCRYPTION_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    AI_PROVIDER: str = "gemini"
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    AI_REQUEST_TIMEOUT_SECONDS: int = Field(default=60, ge=1, le=120)
    AI_MAX_RETRIES: int = Field(default=3, ge=0, le=5)
    AI_RATE_LIMIT_PER_MINUTE: int = Field(default=20, ge=1, le=1000)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=720, ge=1, le=43200)
    MOCK_SEND_DELAY_SECONDS: float = Field(default=0.05, ge=0, le=5)
    MESSAGE_RETRY_GAP_SECONDS: int = Field(default=60, ge=5, le=86400)
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    PUBLIC_FRONTEND_URL: str = "http://localhost:5173"
    LOGIN_RATE_LIMIT_PER_MINUTE: int = Field(default=10, ge=1, le=1000)
    CORS_ORIGINS: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()