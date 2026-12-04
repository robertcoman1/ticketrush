from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    oidc_issuer: str
    oidc_jwks_url: str
    oidc_audience: str = "ticket-api"
    jwks_cache_seconds: int = 300


@lru_cache
def get_settings() -> Settings:
    return Settings()
