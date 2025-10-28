"""API key authentication middleware and dependencies."""

import logging
from typing import Annotated
from fastapi import Header, HTTPException, status
from app.config import settings

logger = logging.getLogger(__name__)


async def verify_api_key(
    x_api_key: Annotated[str | None, Header()] = None
) -> str:
    """
    Verify API key from X-API-Key header.
    
    If AUTH_ENABLED is False, authentication is bypassed (for development only).
    
    Args:
        x_api_key: API key from request header
        
    Returns:
        The validated API key or "dev-bypass" if auth is disabled
        
    Raises:
        HTTPException: If API key is missing or invalid (only when auth is enabled)
    """
    # Bypass authentication if disabled (development mode)
    if not settings.auth_enabled:
        logger.warning("⚠️  Authentication is DISABLED - bypassing API key check")
        return "dev-bypass"
    
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Please provide X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    if x_api_key not in settings.api_keys:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    return x_api_key

