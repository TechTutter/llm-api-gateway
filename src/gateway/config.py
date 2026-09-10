from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEV = "dev"
    PROD = "prod"


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GATEWAY_",
        env_file=".env",
        extra="forbid",
        frozen=True,
    )

    environment: Environment
    database_url: PostgresDsn
    redis_url: RedisDsn

    log_level: LogLevel = LogLevel.INFO
    models_file: Path = Path("config/models.yaml")


@lru_cache(maxsize=1)
def get_config() -> Config:
    """Read the config once, then serve the cached instance.

    Cached because settings are immutable for the lifetime of the process, and
    because it must be callable outside a request (app startup, lifespan).
    Tests reset the cache with `get_config.cache_clear()`.
    """
    # Pyright/Pylance has no equivalent of the pydantic mypy plugin: it cannot
    # know BaseSettings fills these fields from the environment. mypy is clean.
    return Config()  # pyright: ignore[reportCallIssue]
