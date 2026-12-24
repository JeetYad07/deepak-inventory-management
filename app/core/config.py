from decimal import Decimal
from typing import List, Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Values published in this repository, so never safe in production
PUBLIC_SECRET_KEYS = {
    "supersecret_manufacturing_dev_jwt_key_9876543210",
    "CHANGE_THIS_TO_A_SECURE_RANDOM_SECRET_KEY_IN_PRODUCTION",
}
PUBLIC_PASSWORDS = {"AdminOwnerPassword123!", "SupervisorPassword123!"}


class Settings(BaseSettings):
    PROJECT_NAME: str = "Manufacturing Production & Worker Management System"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "supersecret_manufacturing_dev_jwt_key_9876543210"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8
    # Supervisors enter data all day on one phone, so they stay signed in longer
    SUPERVISOR_SIGN_IN_DAYS: int = 30
    MAX_WRONG_PASSWORDS: int = 5
    WRONG_PASSWORD_WAIT_MINUTES: int = 15

    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Websites allowed to call the API from a browser
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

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

    # How far packed weight may exceed accepted pieces x piece weight
    PACKING_WEIGHT_TOLERANCE_PERCENT: Decimal = Decimal("5")

    @property
    def sync_database_url(self) -> str:
        if self.DATABASE_URL:
            # Name the driver explicitly: SQLAlchemy's default for PostgreSQL varies by version
            for prefix in ("postgresql://", "postgres://"):
                if self.DATABASE_URL.startswith(prefix):
                    return "postgresql+psycopg2://" + self.DATABASE_URL[len(prefix):]
            return self.DATABASE_URL
        return f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    @model_validator(mode="after")
    def refuse_unsafe_production_settings(self) -> "Settings":
        if self.ENVIRONMENT.strip().lower() != "production":
            return self
        problems = []
        if self.SECRET_KEY in PUBLIC_SECRET_KEYS or len(self.SECRET_KEY) < 32:
            problems.append("SECRET_KEY must be a private random value of at least 32 characters")
        for name in ("FIRST_SUPERUSER_PASSWORD", "FIRST_SUPERVISOR_PASSWORD"):
            if getattr(self, name) in PUBLIC_PASSWORDS:
                problems.append(f"{name} must not be the published example password")
        if "*" in self.CORS_ORIGINS:
            problems.append("CORS_ORIGINS must list the allowed websites instead of '*'")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,  # keeps secrets out of startup errors
    )


settings = Settings()
