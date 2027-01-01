from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from urllib.parse import urlsplit


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "alumni_crm"
    postgres_user: str = "postgres"
    postgres_password: SecretStr | None = None
    database_url_override: SecretStr | None = Field(default=None, validation_alias='DATABASE_URL')
    postgres_sslmode: str | None = None
    vercel: bool = False
    auto_create_tables: bool = True
    cors_origins: list[str] = Field(default_factory=lambda: ['http://localhost:5173', 'http://127.0.0.1:5173'])
    jwt_secret: SecretStr | None = None
    access_token_minutes: int = Field(default=60, ge=1, le=1440)
    frontend_url: str = 'http://localhost:5173'
    smtp_enabled: bool = False
    smtp_host: str = ''
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ''
    smtp_password: SecretStr | None = None
    smtp_from: str = ''
    smtp_security: str = 'starttls'
    invitation_hours: int = Field(default=48, ge=1, le=168)

    @model_validator(mode='after')
    def database_configuration(self):
        if self.database_url_override:
            try:
                url = make_url(self.database_url_override.get_secret_value())
                if url.drivername not in ('postgres', 'postgresql', 'postgresql+psycopg') or not url.host or not url.database:
                    raise ValueError('URL PostgreSQL requise')
            except (ArgumentError, ValueError):
                raise ValueError('DATABASE_URL doit contenir une URL PostgreSQL valide') from None
        elif self.postgres_password is None:
            raise ValueError('Configurez DATABASE_URL ou les parametres POSTGRES_*')
        for origin in self.cors_origins:
            parsed = urlsplit(origin)
            if '*' in origin or parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.path not in ('', '/') or parsed.query or parsed.fragment or parsed.username:
                raise ValueError('CORS_ORIGINS doit contenir des origines HTTP(S) explicites')
        return self

    @property
    def allowed_origins(self) -> list[str]:
        origins = list(self.cors_origins)
        frontend = urlsplit(self.frontend_url)
        if frontend.scheme in ('http', 'https') and frontend.netloc and not frontend.username:
            origin = f'{frontend.scheme}://{frontend.netloc}'
            if origin not in origins:
                origins.append(origin)
        return [origin.rstrip('/') for origin in origins]

    @property
    def database_url(self) -> URL:
        if self.database_url_override:
            return make_url(self.database_url_override.get_secret_value()).set(drivername='postgresql+psycopg')
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            query={'sslmode': self.postgres_sslmode} if self.postgres_sslmode else {},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
