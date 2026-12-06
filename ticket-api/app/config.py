from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    database_url: str
    database_password_file: Path | None = None
    oidc_issuer: str
    oidc_jwks_url: str
    oidc_audience: str = "ticket-api"
    jwks_cache_seconds: int = 300

    def sqlalchemy_url(self) -> URL:
        """DATABASE_URL, with the password from the Docker secret file when one is given."""
        url = make_url(self.database_url)
        if self.database_password_file is not None:
            url = url.set(password=self.database_password_file.read_text().strip())
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
