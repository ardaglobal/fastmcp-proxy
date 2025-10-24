"""Configuration management for MCP Proxy Server."""

from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application settings
    app_name: str = Field(default="MCP Proxy Server", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    debug: bool = Field(default=False, alias="DEBUG")
    
    # MCP Server settings
    mcp_server_url: str = Field(
        default="https://arda-insights.fastmcp.app/mcp",
        alias="MCP_SERVER_URL"
    )
    mcp_timeout: float = Field(default=30.0, alias="MCP_TIMEOUT")
    
    # Authentication settings
    api_keys: List[str] = Field(
        default_factory=lambda: ["dev-key-123"],  # Default for development only
        alias="API_KEYS"
    )
    
    # CORS settings
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"],
        alias="CORS_ORIGINS"
    )
    cors_allow_credentials: bool = Field(default=True, alias="CORS_ALLOW_CREDENTIALS")
    cors_allow_methods: List[str] = Field(
        default_factory=lambda: ["*"],
        alias="CORS_ALLOW_METHODS"
    )
    cors_allow_headers: List[str] = Field(
        default_factory=lambda: ["*"],
        alias="CORS_ALLOW_HEADERS"
    )
    
    # Logging settings
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


# Global settings instance
settings = Settings()

