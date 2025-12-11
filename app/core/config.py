import os
from functools import lru_cache
from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    mongo_uri: str = Field("mongodb://localhost:27017", env="MONGO_URI")
    master_db: str = Field("org_master_db", env="MASTER_DB")
    jwt_secret: str = Field(..., env="JWT_SECRET")
    jwt_algorithm: str = Field("HS256", env="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(60, env="ACCESS_TOKEN_EXPIRE_MINUTES")

    class Config:
        env_file = os.getenv("ENV_FILE", ".env")
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

