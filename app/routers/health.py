"""Health check endpoints."""

import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.mcp_client import MCPClientManager, get_mcp_client
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    
    Returns:
        Server health status
    """
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version
    }


@router.get("/mcp")
async def mcp_health_check(
    mcp_client: MCPClientManager = Depends(get_mcp_client)
) -> Dict[str, Any]:
    """
    Detailed MCP server connectivity check.
    
    Args:
        mcp_client: MCP client manager instance
        
    Returns:
        MCP server health and connectivity status
        
    Raises:
        HTTPException: If MCP server is unreachable
    """
    try:
        # Ping the MCP server
        is_reachable = await mcp_client.ping()
        
        if not is_reachable:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="MCP server is unreachable"
            )
        
        # Get list of available tools
        tools = await mcp_client.list_tools()
        
        return {
            "status": "healthy",
            "mcp_server_url": settings.mcp_server_url,
            "connected": mcp_client.is_connected,
            "tools_available": len(tools),
            "tools": [tool["name"] for tool in tools]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MCP health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"MCP server health check failed: {str(e)}"
        )

