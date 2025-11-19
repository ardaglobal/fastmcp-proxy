"""Configuration management for MCP Proxy Server."""

import os
from typing import List, Dict, Optional, Union
from pathlib import Path
from datetime import datetime
import yaml
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiKeyConfig(BaseModel):
    """Configuration for a single API key with server access control."""
    
    key: str = Field(..., description="The actual API key value")
    name: str = Field(..., description="Human-readable name for the API key")
    description: str = Field(..., description="Description of the API key's purpose")
    allowed_servers: Union[List[str], str] = Field(..., description="List of allowed server names, or '*' for all servers")
    created_at: str = Field(..., description="Creation date of the API key")
    
    def has_access_to_server(self, server_name: str) -> bool:
        """Check if this API key has access to the specified server."""
        # Special case: "*" means access to all servers
        if self.allowed_servers == "*":
            return True
        
        # If allowed_servers is a list, check if server_name is in it
        if isinstance(self.allowed_servers, list):
            return server_name in self.allowed_servers
        
        return False
    
    def get_allowed_servers_list(self, all_servers: List[str]) -> List[str]:
        """Get the list of allowed servers, expanding '*' if necessary."""
        if self.allowed_servers == "*":
            return all_servers
        return self.allowed_servers if isinstance(self.allowed_servers, list) else []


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
    
    # API Keys configuration file path
    api_keys_config_path: str = Field(
        default="api-keys.yaml",
        alias="API_KEYS_CONFIG_PATH"
    )
    
    # Authentication settings
    auth_enabled: bool = Field(default=True, alias="AUTH_ENABLED")
    # Legacy: List of API keys from environment (for backward compatibility)
    # If api-keys.yaml exists, it takes precedence over this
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


def load_api_keys_configuration(config_path: str = "api-keys.yaml") -> Dict[str, ApiKeyConfig]:
    """
    Load and validate API keys configuration from YAML file.
    
    Args:
        config_path: Path to API keys configuration file
        
    Returns:
        Dictionary mapping API key strings to ApiKeyConfig objects
        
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
        # If no config file found, return empty dict (will fallback to env vars)
        return {}
    
    with open(config_file, 'r') as f:
        config_data = yaml.safe_load(f)
    
    # Parse API keys configuration
    api_keys_dict = {}
    if config_data and "api_keys" in config_data:
        for key_value, key_config in config_data["api_keys"].items():
            api_keys_dict[key_value] = ApiKeyConfig(
                key=key_value,
                name=key_config.get("name", ""),
                description=key_config.get("description", ""),
                allowed_servers=key_config.get("allowed_servers", []),
                created_at=key_config.get("created_at", "")
            )
    
    return api_keys_dict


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

# Global API keys configuration
# Load from YAML file if exists, otherwise use environment-based keys
api_keys_config = load_api_keys_configuration(settings.api_keys_config_path)


def get_api_key_config(api_key: str) -> Optional[ApiKeyConfig]:
    """
    Get API key configuration by key value.
    
    Supports both YAML-based configuration and legacy environment-based keys.
    
    Args:
        api_key: The API key string to lookup
        
    Returns:
        ApiKeyConfig if found, None otherwise
    """
    # First, check YAML-based configuration
    if api_key in api_keys_config:
        return api_keys_config[api_key]
    
    # Fallback: Check legacy environment-based API keys
    # These keys have full access to all servers (for backward compatibility)
    if api_key in settings.api_keys:
        return ApiKeyConfig(
            key=api_key,
            name="legacy-env-key",
            description="API key from environment variable (full access)",
            allowed_servers="*",  # Full access for legacy keys
            created_at=""
        )
    
    return None


def is_valid_api_key(api_key: str) -> bool:
    """
    Check if an API key is valid.
    
    Args:
        api_key: The API key string to validate
        
    Returns:
        True if valid, False otherwise
    """
    return get_api_key_config(api_key) is not None

