"""应用配置：全部通过环境变量或 .env 注入。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "DeepSeek Chat API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api"

    # 数据库
    database_url: str = (
        "mysql+pymysql://deepseek:deepseek_pass@localhost:3306/deepseek_chat?charset=utf8mb4"
    )
    db_connect_retries: int = 30
    db_connect_interval_seconds: float = 2.0

    # 认证
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080

    # DeepSeek
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model_flash: str = "deepseek-flash"
    deepseek_model_pro: str = "deepseek-v4-pro"
    deepseek_mock: bool = False
    deepseek_search_count: int = 5
    request_timeout_seconds: float = 300.0

    # 对话限制
    max_history_messages: int = 40
    max_content_chars: int = 8000

    # 其他
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def flash_model_id(self) -> str:
        return self.deepseek_model_flash.strip() or "deepseek-flash"

    @property
    def pro_model_id(self) -> str:
        return self.deepseek_model_pro.strip() or "deepseek-v4-pro"


@lru_cache
def get_settings() -> Settings:
    return Settings()
