import logging
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

_PLACEHOLDER_SECRETS = (
    "remplace_moi",
    "change_me",
    "changeme",
    "secret",
)


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    DATABASE_URL: str
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("JWT_ALGORITHM")
    @classmethod
    def enforce_hs256(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("Seul l'algorithme HS256 est accepté.")
        return value

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        value = value.strip()
        if value.startswith("postgres://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgres://")
        elif value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql://")

        if value.startswith("postgresql+psycopg://"):
            parts = urlsplit(value)
            if parts.hostname and parts.hostname.lower() not in {"localhost", "127.0.0.1", "::1"}:
                query = dict(parse_qsl(parts.query, keep_blank_values=True))
                query.setdefault("sslmode", "require")
                value = urlunsplit(parts._replace(query=urlencode(query)))
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def reject_unsafe_production_settings(self) -> "Settings":
        if self.ENVIRONMENT != "production":
            return self
        secret = self.JWT_SECRET_KEY.strip().lower()
        if (
            len(self.JWT_SECRET_KEY) < 32
            or any(placeholder in secret for placeholder in _PLACEHOLDER_SECRETS)
        ):
            raise ValueError("JWT_SECRET_KEY est trop faible pour la production.")
        if self.DATABASE_URL.startswith("sqlite"):
            raise ValueError("SQLite n'est pas accepté en production.")
        if not self.cors_origins_list or "*" in self.cors_origins_list:
            raise ValueError("CORS_ORIGINS doit lister des origines explicites en production.")
        return self


settings = Settings()

if settings.ENVIRONMENT != "production" and (
    len(settings.JWT_SECRET_KEY) < 32 or "remplace_moi" in settings.JWT_SECRET_KEY
):
    logger.warning(
        "JWT_SECRET_KEY est une valeur de développement. Ne l'utilisez pas en production."
    )
