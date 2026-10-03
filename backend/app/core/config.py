from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration (SDD §10.2). Business parameters live in the DB, not here."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    # Connection used by the API (least-privileged role in docker compose).
    database_url: str = "postgresql+psycopg://pointage:pointage@localhost:5432/pointage"
    # Connection used by Alembic (schema owner). Defaults to database_url.
    migrations_database_url: str | None = None

    jwt_secret: str = "dev-secret-change-me-dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_ttl: int = 900  # 15 min (NFR-SEC-02)
    jwt_refresh_ttl: int = 2_592_000  # 30 days

    cors_origins: list[str] = ["http://localhost:5173"]
    refresh_cookie_secure: bool = False
    default_tz: str = "Africa/Casablanca"
    log_level: str = "INFO"

    # NFR-LEG-04: raw positions are anonymised after this many months (DE-JOB-04).
    position_retention_months: int = 12

    login_rate_limit: int = 5  # attempts
    login_rate_window_sec: int = 300  # per 5 min (NFR-SEC-07)

    @property
    def docs_enabled(self) -> bool:
        return self.env != "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()
