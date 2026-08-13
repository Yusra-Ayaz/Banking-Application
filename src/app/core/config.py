"""Environment-based application configuration."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables or a local .env file."""

    app_name: str = "Digital Wallet Banking API"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    database_url: str = ""
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60
    cors_origins: str = ""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    def require_production_secrets(self) -> None:
        """Reject unsafe production configuration before serving requests."""
        if self.app_env.lower() in {"production", "prod"}:
            if self.debug:
                raise RuntimeError("DEBUG must be false in production.")
            if not self.jwt_secret:
                raise RuntimeError("JWT_SECRET must be configured in production.")

    @property
    def allowed_cors_origins(self) -> list[str]:
        """Return the explicit browser origins permitted to call the API."""
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()


settings = get_settings()
