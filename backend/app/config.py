"""
Application configuration loaded from environment variables.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings

from app.models import Strategy


class Settings(BaseSettings):
    redis_url: str = "redis://redis:6379/0"
    data_dir: Path = Path("/code/data")
    servers_file: str = "servers.json"
    requests_file: str = "requests.csv"
    run_file: str = "run.jsonl"
    run_meta_file: str = "run_meta.json"
    runs_dir: str = "runs"
    tick_seconds: int = 1
    max_ticks: int = 100000
    strategy: Strategy = "fcfs-exclusive"

    @property
    def servers_path(self) -> Path:
        return self.data_dir / self.servers_file

    @property
    def requests_path(self) -> Path:
        return self.data_dir / self.requests_file

    @property
    def run_path(self) -> Path:
        return self.data_dir / self.run_file

    @property
    def run_meta_path(self) -> Path:
        return self.data_dir / self.run_meta_file

    @property
    def runs_path(self) -> Path:
        return self.data_dir / self.runs_dir


@lru_cache
def get_settings() -> Settings:
    return Settings()
