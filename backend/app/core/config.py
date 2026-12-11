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

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_dev(self) -> bool:
        return self.app_env.lower() in {"dev", "local", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
