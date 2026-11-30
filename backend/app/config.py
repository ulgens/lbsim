"""
Application configuration loaded from environment variables.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_url: str = "redis://redis:6379/0"
    data_dir: Path = Path("/code/data")
    servers_file: str = "servers.json"

    @property
    def servers_path(self) -> Path:
        return self.data_dir / self.servers_file


@lru_cache
def get_settings() -> Settings:
    return Settings()
