# backend/config.py
"""全局配置：从 .env 读取环境变量，供全项目使用。"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置项，字段名与环境变量自动映射（大小写不敏感）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Mock 模式开关，true 时无需 API Key
    mock_mode: bool = Field(default=True, description="Mock 模式开关")
    # 真实 LLM API Key，勿提交到 Git
    llm_api_key: str = Field(default="", description="LLM API Key")
    # OpenAI 兼容接口地址
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="LLM API 基础地址",
    )
    # 模型名称
    llm_model: str = Field(default="gpt-4o-mini", description="LLM 模型名")
    # 服务监听地址
    host: str = Field(default="0.0.0.0", description="监听地址")
    # 服务监听端口
    port: int = Field(default=8000, description="监听端口")


settings = Settings()
