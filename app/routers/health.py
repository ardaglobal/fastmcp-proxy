"""Health check endpoints."""

import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.mcp_client import MCPClientManager, get_mcp_client
from app.config import settings, servers_config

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
    server_name: str | None = None,
    mcp_client: MCPClientManager = Depends(get_mcp_client)
) -> Dict[str, Any]:
    """
    Detailed MCP server connectivity check.
    
    Args:
        server_name: Optional server name to check (checks all enabled servers if not specified)
        mcp_client: MCP client manager instance
        
    Returns:
        MCP server health and connectivity status
        
    Raises:
        HTTPException: If MCP server(s) are unreachable
    """
    try:
        if server_name:
            # Check specific server
            return await _check_single_server(server_name, mcp_client)
        else:
            # Check all enabled servers
            return await _check_all_servers(mcp_client)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MCP health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"MCP server health check failed: {str(e)}"
        )


async def _check_single_server(server_name: str, mcp_client: MCPClientManager) -> Dict[str, Any]:
    """Check health of a single MCP server."""
    server_config = servers_config.get_server(server_name)
    if not server_config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Server '{server_name}' not found in configuration"
        )
    
    if not server_config.enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Server '{server_name}' is disabled"
        )
    
    # Ping the MCP server
    is_reachable = await mcp_client.ping(server_name)
    
    if not is_reachable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"MCP server '{server_name}' is unreachable"
        )
    
    # Get list of available tools
    tools = await mcp_client.list_tools(server_name)
    
    return {
        "status": "healthy",
        "server_name": server_name,
        "server_url": server_config.url,
        "server_type": server_config.type,
        "connected": mcp_client.is_connected(server_name),
        "tools_available": len(tools),
        "tools": [tool["name"] for tool in tools]
    }


async def _check_all_servers(mcp_client: MCPClientManager) -> Dict[str, Any]:
    """Check health of all enabled MCP servers."""
    enabled_servers = servers_config.get_enabled_servers()
    server_statuses = []
    all_healthy = True
    
    for server in enabled_servers:
        try:
            is_reachable = await mcp_client.ping(server.name)
            tools = []
            tools_count = 0
            
            if is_reachable:
                try:
                    tools = await mcp_client.list_tools(server.name)
                    tools_count = len(tools)
                except Exception as e:
                    logger.warning(f"Could not list tools for '{server.name}': {e}")
            else:
                all_healthy = False
            
            server_statuses.append({
                "name": server.name,
                "url": server.url,
                "type": server.type,
                "status": "healthy" if is_reachable else "unreachable",
                "connected": mcp_client.is_connected(server.name),
                "tools_available": tools_count
            })
        except Exception as e:
            logger.error(f"Health check failed for '{server.name}': {e}")
            all_healthy = False
            server_statuses.append({
                "name": server.name,
                "url": server.url,
                "type": server.type,
                "status": "error",
                "connected": False,
                "error": str(e)
            })
    
    if not all_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="One or more MCP servers are unhealthy"
        )
    
    return {
        "status": "healthy",
        "default_server": servers_config.default_server,
        "servers_checked": len(server_statuses),
        "servers": server_statuses
    }

