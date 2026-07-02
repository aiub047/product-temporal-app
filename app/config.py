from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import settings as fallback_settings


class Settings(BaseSettings):
    temporal_address: str = Field(
        fallback_settings.TEMPORAL_ADDRESS,
        alias="TEMPORAL_ADDRESS",
    )
    temporal_namespace: str = Field(
        fallback_settings.TEMPORAL_NAMESPACE,
        alias="TEMPORAL_NAMESPACE",
    )
    temporal_task_queue: str = Field(
        fallback_settings.TEMPORAL_TASK_QUEUE,
        alias="TEMPORAL_TASK_QUEUE",
    )

    external_product_api_base_url: str = Field(
        fallback_settings.EXTERNAL_PRODUCT_API_BASE_URL,
        alias="EXTERNAL_PRODUCT_API_BASE_URL",
    )

    oracle_user: str = Field(fallback_settings.ORACLE_USER, alias="ORACLE_USER")
    oracle_password: str = Field(
        fallback_settings.ORACLE_PASSWORD,
        alias="ORACLE_PASSWORD",
    )
    oracle_dsn: str = Field(fallback_settings.ORACLE_DSN, alias="ORACLE_DSN")

    api_host: str = Field(fallback_settings.API_HOST, alias="API_HOST")
    api_port: int = Field(fallback_settings.API_PORT, alias="API_PORT")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
