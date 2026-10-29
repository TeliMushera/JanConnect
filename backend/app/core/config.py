from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str = "development-only-change-before-production"
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    AI_PROVIDER: str = "gemini"
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    AI_REQUEST_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=120)
    AI_MAX_RETRIES: int = Field(default=1, ge=0, le=5)
    AI_RATE_LIMIT_PER_MINUTE: int = Field(default=20, ge=1, le=1000)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=720, ge=1, le=43200)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()