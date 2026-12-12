from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置，全部可通过 .env 覆盖。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "A股研究助手"
    app_env: str = "dev"
    api_prefix: str = "/api"

    database_url: str = "sqlite+aiosqlite:///./dev.db"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "dev-secret-change-me-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:3000"

    llm_provider: str = "deepseek"
    llm_api_key: str = ""
    llm_model: str = "deepseek-flash"
    llm_base_url: str = "https://api.deepseek.com"

    tushare_token: str = ""

    default_plan: str = "free"
    chat_max_tokens: int = 1024
    chat_max_input_tokens: int = 8000
    ranking_max_limit: int = 100
    ranking_default_exclude_st: bool = True
    export_enabled: bool = True
    max_export_rows: int = 10000

    cache_enabled: bool = True
    cache_default_ttl: int = 30
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 1800

    rate_limit_enabled: bool = True
    rate_limit_login_per_minute: int = 10
    rate_limit_chat_per_minute: int = 30
    rate_limit_export_per_minute: int = 10
    rate_limit_default_per_minute: int = 240
    trust_proxy_headers: bool = False

    csrf_enabled: bool = True
    csrf_cookie_name: str = "csrf_token"
    csrf_header_name: str = "X-CSRF-Token"

    trusted_hosts: str = "*"
    alert_webhook_url: str = ""
    alert_webhook_timeout: int = 10
    backup_dir: str = "backups"
    backup_keep_days: int = 7
    pg_dump_bin: str = "pg_dump"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [
            item.strip()
            for item in self.trusted_hosts.split(",")
            if item.strip()
        ] or ["*"]

    @property
    def is_dev(self) -> bool:
        return self.app_env.lower() in {"dev", "local", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
