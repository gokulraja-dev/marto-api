from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str
    APP_VERSION: str
    APP_DESCRIPTION: str
    DEBUG: bool

    DATABASE_URL: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Uploaded images. Empty = <project>/media. Must be an absolute path when set.
    MEDIA_ROOT: str = ""

    LOG_LEVEL: str = "INFO"

    # In-process rate limits (per client IP). Nginx limits are the first line of defence;
    # see docs/DEPLOYMENT.md. Counts every attempt, successful or not.
    RATE_LIMIT_ENABLED: bool = True
    LOGIN_RATE_LIMIT_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60
    REGISTER_RATE_LIMIT_ATTEMPTS: int = 10
    REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = 600

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_common_settings(self) -> Settings:
        if self.LOG_LEVEL.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
        if self.MEDIA_ROOT and not Path(self.MEDIA_ROOT).is_absolute():
            raise ValueError("MEDIA_ROOT must be an absolute path")
        for name in (
            "LOGIN_RATE_LIMIT_ATTEMPTS",
            "LOGIN_RATE_LIMIT_WINDOW_SECONDS",
            "REGISTER_RATE_LIMIT_ATTEMPTS",
            "REGISTER_RATE_LIMIT_WINDOW_SECONDS",
        ):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1")
        return self

    @model_validator(mode="after")
    def validate_production_settings(self) -> Settings:
        # Fail fast at startup when a production (DEBUG=false) deployment is misconfigured.
        # Development (DEBUG=true) is left untouched.
        if self.DEBUG:
            return self
        if len(self.JWT_SECRET_KEY) < 32 or "change" in self.JWT_SECRET_KEY.lower():
            raise ValueError(
                "JWT_SECRET_KEY must be a random value of at least 32 characters when DEBUG=false"
            )
        if self.JWT_ALGORITHM not in {"HS256", "HS384", "HS512"}:
            raise ValueError("JWT_ALGORITHM must be one of HS256, HS384, HS512")
        return self


settings = Settings()