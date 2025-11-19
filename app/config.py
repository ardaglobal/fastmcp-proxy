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
    allowed_servers: Optional[Union[List[str], str]] = Field(
        default=None, 
        description="List of allowed server names, or '*' for all servers (mutually exclusive with disallowed_servers)"
    )
    disallowed_servers: Optional[List[str]] = Field(
        default=None,
        description="List of servers to block access to - grants access to all other servers (mutually exclusive with allowed_servers)"
    )
    created_at: str = Field(..., description="Creation date of the API key")
    
    @validator('disallowed_servers')
    def validate_exclusive_access_control(cls, disallowed, values):
        """Ensure only one of allowed_servers or disallowed_servers is set."""
        allowed = values.get('allowed_servers')
        if allowed is not None and disallowed is not None:
            raise ValueError("Cannot specify both 'allowed_servers' and 'disallowed_servers' - use only one")
        if allowed is None and disallowed is None:
            raise ValueError("Must specify either 'allowed_servers' or 'disallowed_servers'")
        return disallowed
    
    def has_access_to_server(self, server_name: str) -> bool:
        """Check if this API key has access to the specified server."""
        # If using disallowed_servers, grant access to all servers EXCEPT those in the list
        if self.disallowed_servers is not None:
            return server_name not in self.disallowed_servers
        
        # If using allowed_servers with "*", grant access to all servers
        if self.allowed_servers == "*":
            return True
        
        # If using allowed_servers as a list, check if server_name is in it
        if isinstance(self.allowed_servers, list):
            return server_name in self.allowed_servers
        
        return False
    
    def get_allowed_servers_list(self, all_servers: List[str]) -> List[str]:
        """Get the list of allowed servers, expanding '*' or disallowed_servers if necessary."""
        # If using disallowed_servers, return all servers except those disallowed
        if self.disallowed_servers is not None:
            return [s for s in all_servers if s not in self.disallowed_servers]
        
        # If using allowed_servers with "*", return all servers
        if self.allowed_servers == "*":
            return all_servers
        
        # If using allowed_servers as a list, return it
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
                allowed_servers=key_config.get("allowed_servers"),
                disallowed_servers=key_config.get("disallowed_servers"),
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
    
    Args:
        api_key: The API key string to lookup
        
    Returns:
        ApiKeyConfig if found, None otherwise
    """
    # Check YAML-based configuration
    if api_key in api_keys_config:
        return api_keys_config[api_key]
    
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

