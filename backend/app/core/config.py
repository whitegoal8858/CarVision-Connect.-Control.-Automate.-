import os
from typing import List, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ASIS 1 Backend"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # Database
    # Defaults to SQLite local async database for fast testing; can be overridden by MySQL in .env
    DATABASE_URL: str = "sqlite+aiosqlite:///./asis_local.db"

    # AI Provider
    AI_PROVIDER: str = "gemini"  # "gemini" or "mock"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Spotify MCP Server Integration
    SPOTIFY_CLIENT_ID: str = ""
    SPOTIFY_CLIENT_SECRET: str = ""
    SPOTIFY_REFRESH_TOKEN: str = ""
    SPOTIFY_REDIRECT_URI: str = "http://localhost:8888/callback"
    SPOTIFY_MCP_SERVER_URL: str = "http://localhost:3000"
    MCP_ENABLED: bool = True

    # Security
    API_SECRET_KEY: str = "asis_development_secret_change_in_production"
    ALLOWED_ORIGINS: List[str] = ["*"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
