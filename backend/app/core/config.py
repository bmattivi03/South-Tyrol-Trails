from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "OpenDataHub Hiking Platform"
    DATABASE_URL: str = "postgresql+asyncpg://user:password@postgres:5432/opendatahub"
    REDIS_HOST: str = "redis"
    
    # Auth
    SECRET_KEY: str = "your-secret-key-change-me-in-prod"
    
    class Config:
        env_file = ".env"

settings = Settings()
