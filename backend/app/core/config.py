"""
Athlete Management Platform - Core Configuration
Pydantic Settings-based centralized environment configuration.
"""

from typing import List, Union, Optional
from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import json
import os


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    APP_NAME: str = "Athlete Management Platform API"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "postgresql://postgres@localhost:5432/athlete_mgmt"
    TEST_DATABASE_URL: str = "postgresql://postgres@localhost:5432/athlete_mgmt_test"

    # Database Connection Pool Settings
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Authentication & Security
    SECRET_KEY: str = "insecure_dev_secret_key_needs_override_32_bytes_min"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS & Allowed Hosts
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    ]
    ALLOWED_HOSTS: Union[List[str], str] = ["localhost", "127.0.0.1", "0.0.0.0"]

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "text"  # "text" for human-readable dev; "json" for structured prod

    # Prometheus Metrics & Observability
    METRICS_ENABLED: bool = True
    METRICS_HTTP_AUTH_TOKEN: Optional[str] = None
    METRICS_ALLOWED_IPS: Union[List[str], str] = []

    # Wearable & External Integrations (Phase 7)
    INTEGRATION_TOKEN_ENCRYPTION_KEY: Optional[str] = None
    STRAVA_CLIENT_ID: Optional[str] = None
    STRAVA_CLIENT_SECRET: Optional[str] = None
    STRAVA_WEBHOOK_VERIFY_TOKEN: Optional[str] = None
    GOOGLE_HEALTH_CLIENT_ID: Optional[str] = None
    GOOGLE_HEALTH_CLIENT_SECRET: Optional[str] = None

    @field_validator("CORS_ORIGINS", "ALLOWED_HOSTS", "METRICS_ALLOWED_IPS", mode="before")
    @classmethod
    def assemble_string_list(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed]
            except Exception:
                return [i.strip() for i in v.split(",") if i.strip()]
        return v if isinstance(v, list) else []

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        """
        Validate security and reliability constraints when running in production.
        Prevents silent fallback to insecure development defaults.
        """
        if self.ENVIRONMENT.lower() == "production":
            # 1. DEBUG must be explicitly disabled
            if self.DEBUG:
                raise ValueError("Production configuration error: DEBUG must be False in production.")

            # 2. SECRET_KEY must be sufficiently long and not a development placeholder
            insecure_markers = ["dev", "insecure", "placeholder", "override", "change_in_production"]
            if len(self.SECRET_KEY) < 32:
                raise ValueError("Production configuration error: SECRET_KEY must be at least 32 characters long.")
            for marker in insecure_markers:
                if marker in self.SECRET_KEY.lower():
                    raise ValueError(f"Production configuration error: SECRET_KEY contains insecure marker '{marker}'.")

            # 3. Prometheus metrics access control in production
            if self.METRICS_ENABLED:
                has_token = bool(self.METRICS_HTTP_AUTH_TOKEN and len(self.METRICS_HTTP_AUTH_TOKEN) >= 16)
                has_ip_restriction = bool(self.METRICS_ALLOWED_IPS and len(self.METRICS_ALLOWED_IPS) > 0)
                if not (has_token or has_ip_restriction):
                    raise ValueError(
                        "Production configuration error: METRICS_ENABLED is True, but neither METRICS_HTTP_AUTH_TOKEN "
                        "(min 16 chars) nor METRICS_ALLOWED_IPS is configured. Public exposure of /metrics in production is prohibited."
                    )

            # 4. CORS origins validation: wildcard is prohibited in production
            origins = self.CORS_ORIGINS if isinstance(self.CORS_ORIGINS, list) else [self.CORS_ORIGINS]
            if "*" in origins:
                raise ValueError("Production configuration error: Wildcard '*' in CORS_ORIGINS is prohibited in production.")

            # 5. Default log format in production should be json unless explicitly overridden
            if self.LOG_FORMAT != "json":
                pass

        return self

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.lower() == "development"

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


settings = Settings()
