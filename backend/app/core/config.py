from functools import lru_cache
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = "RK-ORBIT"
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = "sqlite+aiosqlite:///./rk_orbit_dev.db"
    test_database_url: str = "sqlite+aiosqlite:///./rk_orbit_test.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # Security / JWT
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Optional Redis
    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_enabled: bool = False

    # Cloud Providers
    default_cloud_provider: str = "synthetic"
    enable_live_aws: bool = False
    aws_default_region: str = "us-east-1"
    aws_credential_profile: str = ""

    # Change Safety
    enable_production_writes: bool = False
    approval_default_ttl_minutes: int = 60

    # AI Assistant
    ai_provider_mode: str = "demo"
    ai_llm_api_key: str = ""
    ai_llm_model: str = "gemini-2.5-flash"
    ai_llm_base_url: str = ""

    # Monitoring Collector
    enable_metric_collector: bool = False
    metric_collection_interval_seconds: int = 60

    # Seed
    seed_demo_data: bool = True
    demo_admin_email: str = "admin@rk-orbit.local"
    demo_admin_password: str = ""
    demo_tenant_name: str = "Acme Cloud Ops"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _normalize_cors(cls, v: str | List[str]) -> str:
        if isinstance(v, list):
            return ",".join(v)
        return v or ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
