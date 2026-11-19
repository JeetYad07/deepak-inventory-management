from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Manufacturing Production & Worker Management System"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "supersecret_manufacturing_dev_jwt_key_9876543210"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8

    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "manufacturing_db"

    # Default fallback to sqlite for frictionless local test / dev if postgres not running
    DATABASE_URL: Optional[str] = None

    FIRST_SUPERUSER_EMAIL: str = "owner@manufacturing.com"
    FIRST_SUPERUSER_PASSWORD: str = "AdminOwnerPassword123!"
    FIRST_SUPERVISOR_EMAIL: str = "supervisor@manufacturing.com"
    FIRST_SUPERVISOR_PASSWORD: str = "SupervisorPassword123!"

    @property
    def sync_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
