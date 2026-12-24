from functools import lru_cache
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Diaspark Hiring API"
    APP_ENV: str = "development"
    FIREBASE_PROJECT_ID: str = "login-2c494"
    FIREBASE_VERIFY_SIGNATURE: bool = False  # Set True in production for full crypto verification
    DATABASE_URL: str = (
        "mssql+pyodbc://sa:Diaspark%401234@mssql:1433/DiasparkHiring"
        "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
    )
    DB_POOL_SIZE: int = Field(default=5, ge=1)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=1)
    REDIS_URL: Optional[str] = None
    JWT_SECRET_KEY: str = "CHANGE_THIS_SUPER_SECRET_KEY_IN_PRODUCTION_DIASPARK"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://localhost"
    AUTO_SEED_ON_STARTUP: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
