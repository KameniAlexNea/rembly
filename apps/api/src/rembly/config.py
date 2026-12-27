from functools import lru_cache

from pydantic import Field, MongoDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", validate_default=True)

    environment: str = Field(default="development", alias="REMBLY_ENV")
    mongodb_uri: MongoDsn = Field(
        default=MongoDsn("mongodb://localhost:27017/rembly?replicaSet=rs0"),
        alias="MONGODB_URI",
    )
    session_secret: str = Field(
        default="development-only-change-me-32-characters",
        alias="SESSION_SECRET",
        min_length=32,
    )
    web_origin: str = Field(default="http://localhost:3000", alias="WEB_ORIGIN")
    session_ttl_hours: int = Field(default=12, alias="SESSION_TTL_HOURS", ge=1, le=168)
    job_poll_seconds: float = Field(default=2.0, alias="JOB_POLL_SECONDS", gt=0)
    llm_base_url: str | None = Field(default=None, alias="LLM_BASE_URL")
    llm_api_key: str | None = Field(default=None, alias="LLM_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_timeout_seconds: float = Field(default=30.0, alias="LLM_TIMEOUT_SECONDS", gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
