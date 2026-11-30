"""
Application configuration loaded from environment variables.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings): ...


@lru_cache
def get_settings() -> Settings:
    return Settings()
