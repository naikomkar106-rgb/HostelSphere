"""Validated settings loaded only at an explicit entry point."""

import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError
from app.core.institution import DEPARTMENTS, HOSTELS

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

LOCAL_DATABASE_URL = "sqlite:///./hostelsphere.db"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
CODE_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,31}")


def parse_codes(value: str) -> frozenset[str]:
    codes = frozenset(item.strip() for item in value.split(","))
    if any(CODE_PATTERN.fullmatch(code) is None for code in codes):
        raise ValueError("Scope lists require comma-separated uppercase codes (1–32 characters).")
    return codes


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"
    database_url: SecretStr | None = None
    hostel_codes: str | None = None
    department_codes: str | None = None
    enable_demo_seed: bool = False
    jwt_secret: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    groq_model: str = Field(default=DEFAULT_GROQ_MODEL, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")
    auth_public_origin: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)

    @property
    def database(self) -> URL:
        raw = self.database_url.get_secret_value() if self.database_url else LOCAL_DATABASE_URL
        try:
            url = make_url(raw)
        except (ArgumentError, ValueError):
            raise ValueError("DATABASE_URL is not a valid SQLAlchemy URL.") from None
        if url.drivername in {"postgres", "postgresql", "postgresql+psycopg"}:
            if not url.host or not url.database or not url.username:
                raise ValueError("PostgreSQL DATABASE_URL requires host, user and database.")
            return url.set(drivername="postgresql+psycopg")
        if url.drivername in {"sqlite", "sqlite+pysqlite"}:
            if url.host or url.username or url.password or url.port or not url.database:
                raise ValueError("SQLite DATABASE_URL requires a file path or :memory:.")
            return url.set(drivername="sqlite+pysqlite")
        raise ValueError("Unsupported DATABASE_URL engine or driver.")

    @property
    def hostels(self) -> frozenset[str]:
        return parse_codes(",".join(HOSTELS) if self.hostel_codes is None else self.hostel_codes)

    @property
    def departments(self) -> frozenset[str]:
        return parse_codes(",".join(DEPARTMENTS) if self.department_codes is None else self.department_codes)

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        database = self.database
        self.hostels
        self.departments
        if self.app_env == "production":
            if not self.database_url or database.get_backend_name() != "postgresql":
                raise ValueError("Production requires an explicit PostgreSQL DATABASE_URL.")
            if database.query.get("sslmode") not in ("require", "verify-ca", "verify-full"):
                raise ValueError("Production PostgreSQL requires TLS via sslmode.")
            if self.enable_demo_seed:
                raise ValueError("Demo seeding must be disabled in production.")
            if not self.hostel_codes or not self.department_codes:
                raise ValueError("Production requires explicit hostel and department code lists.")
            secret = self.jwt_secret.get_secret_value() if self.jwt_secret else ""
            if len(secret.encode("utf-8")) < 32 or secret.lower().startswith(
                ("change-me", "replace-me", "your-secret")
            ):
                raise ValueError("Production requires an operator-provided JWT_SECRET of at least 32 bytes.")
        return self


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        messages = "; ".join(
            f"{'.'.join(map(str, item['loc'])) or 'configuration'}: {item['msg']}"
            for item in error.errors(include_url=False, include_input=False, include_context=False)
        )
        raise RuntimeError(f"Invalid application settings: {messages}") from None
    except SettingsError:
        raise RuntimeError("Invalid application settings source.") from None
