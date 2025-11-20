"""API key authentication middleware and dependencies."""

import logging
from typing import Annotated, Optional
from fastapi import Header, HTTPException, status, Depends
from app.config import settings, get_api_key_config, is_valid_api_key, ApiKeyConfig, servers_config

logger = logging.getLogger(__name__)


async def verify_api_key(
    x_api_key: Annotated[str | None, Header()] = None
) -> ApiKeyConfig:
    """
    Verify API key from X-API-Key header and return configuration.
    
    If AUTH_ENABLED is False, authentication is bypassed (for development only).
    
    Args:
        x_api_key: API key from request header
        
    Returns:
        ApiKeyConfig object with key configuration including allowed servers
        
    Raises:
        HTTPException: If API key is missing or invalid (only when auth is enabled)
    """
    # Bypass authentication if disabled (development mode)
    if not settings.auth_enabled:
        logger.warning("⚠️  Authentication is DISABLED - bypassing API key check")
        # Return a dev bypass config with full access
        return ApiKeyConfig(
            key="dev-bypass",
            name="development",
            description="Development mode - authentication disabled",
            allowed_servers="*",
            created_at=""
        )
    
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Please provide X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    # Get API key configuration
    api_key_config = get_api_key_config(x_api_key)
    if not api_key_config:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    return api_key_config


async def verify_server_access(
    server_name: Optional[str],
    api_key_config: Annotated[ApiKeyConfig, Depends(verify_api_key)]
) -> str:
    """
    Verify that the API key has access to the requested server.
    
    Args:
        server_name: Name of the server to access (required)
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        The actual server name
        
    Raises:
        HTTPException: If server_name is None or API key doesn't have access to the server
    """
    # Require explicit server_name
    if server_name is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="server_name is required"
        )
    
    # Validate that server exists
    server = servers_config.get_server(server_name)
    if not server:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Server '{server_name}' not found in configuration"
        )
    
    # Check if API key has access to this server
    if not api_key_config.has_access_to_server(server_name):
        # Get list of allowed servers for error message
        all_server_names = [s.name for s in servers_config.servers]
        allowed = api_key_config.get_allowed_servers_list(all_server_names)
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. API key '{api_key_config.name}' does not have access to server '{server_name}'",
            headers={
                "X-Allowed-Servers": ",".join(allowed),
                "X-Requested-Server": server_name
            }
        )
    
    return server_name

