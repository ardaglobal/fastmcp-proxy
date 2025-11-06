"""Configuration management for MCP Proxy Server."""

import os
from typing import List, Dict, Optional
from pathlib import Path
import yaml
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServerConfig(BaseModel):
    """Configuration for a single MCP server."""
    
    name: str = Field(..., description="Unique identifier for the server")
    url: str = Field(..., description="MCP server URL")
    type: str = Field(..., description="Server type (e.g., production, development, staging)")
    description: str = Field(..., description="Human-readable description of the server")
    timeout: float = Field(default=30.0, description="Connection timeout in seconds")
    enabled: bool = Field(default=True, description="Whether the server is enabled")


class ServersConfiguration(BaseModel):
    """Configuration for all MCP servers."""
    
    servers: List[ServerConfig] = Field(..., description="List of MCP server configurations")
    default_server: str = Field(..., description="Default server to use when none specified")
    
    @validator("servers")
    def validate_unique_names(cls, servers):
        """Ensure all server names are unique."""
        names = [s.name for s in servers]
        if len(names) != len(set(names)):
            raise ValueError("Server names must be unique")
        return servers
    
    @validator("default_server")
    def validate_default_exists(cls, default_server, values):
        """Ensure default server exists in servers list."""
        if "servers" in values:
            server_names = [s.name for s in values["servers"]]
            if default_server not in server_names:
                raise ValueError(f"Default server '{default_server}' not found in servers list")
        return default_server
    
    def get_server(self, name: str) -> Optional[ServerConfig]:
        """Get server configuration by name."""
        for server in self.servers:
            if server.name == name:
                return server
        return None
    
    def get_enabled_servers(self) -> List[ServerConfig]:
        """Get all enabled servers."""
        return [s for s in self.servers if s.enabled]
    
    def get_default_server(self) -> ServerConfig:
        """Get the default server configuration."""
        server = self.get_server(self.default_server)
        if not server:
            raise ValueError(f"Default server '{self.default_server}' not found")
        return server


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application settings
    app_name: str = Field(default="MCP Proxy Server", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    debug: bool = Field(default=False, alias="DEBUG")
    
    # MCP Servers configuration file path
    servers_config_path: str = Field(
        default="servers.yaml",
        alias="SERVERS_CONFIG_PATH"
    )
    
    # Authentication settings
    auth_enabled: bool = Field(default=True, alias="AUTH_ENABLED")
    api_keys: List[str] = Field(
        default_factory=lambda: ["dev-key-123"],  # Default for development only
        alias="API_KEYS"
    )
    
    # CORS settings - secure by default (empty = no origins allowed)
    # Developers must explicitly set CORS_ORIGINS to ["*"] or specific origins
    cors_origins: List[str] = Field(
        default_factory=list,  # Empty list by default - blocks all origins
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


def load_servers_configuration(config_path: str = "servers.yaml") -> ServersConfiguration:
    """
    Load and validate servers configuration from YAML file.
    
    Args:
        config_path: Path to servers configuration file
        
    Returns:
        Validated ServersConfiguration object
        
    Raises:
        FileNotFoundError: If config file doesn't exist
        ValueError: If configuration is invalid
    """
    # Try multiple potential paths
    potential_paths = [
        Path(config_path),
        Path.cwd() / config_path,
        Path(__file__).parent.parent / config_path,
    ]
    
    config_file = None
    for path in potential_paths:
        if path.exists():
            config_file = path
            break
    
    if not config_file:
        raise FileNotFoundError(
            f"Servers configuration file not found. Tried: {[str(p) for p in potential_paths]}"
        )
    
    with open(config_file, 'r') as f:
        config_data = yaml.safe_load(f)
    
    return ServersConfiguration(**config_data)


# Global settings instance
settings = Settings()

# Global servers configuration
servers_config = load_servers_configuration(settings.servers_config_path)

