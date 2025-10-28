"""Server management endpoints."""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Path
from app.mcp_client import MCPClientManager, get_mcp_client
from app.config import servers_config
from app.auth import verify_api_key

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/servers", tags=["servers"])


@router.get("/list")
async def list_servers(
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key: str = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all configured MCP servers with their connection status.
    
    Args:
        mcp_client: MCP client manager instance
        api_key: Validated API key from header
        
    Returns:
        List of servers with status information
    """
    try:
        statuses = mcp_client.get_all_server_statuses()
        
        return {
            "success": True,
            "default_server": servers_config.default_server,
            "count": len(statuses),
            "servers": [
                {
                    "name": name,
                    **info
                }
                for name, info in statuses.items()
            ]
        }
    except Exception as e:
        logger.error(f"Unexpected error listing servers: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{server_name}")
async def get_server_details(
    server_name: str = Path(..., description="Name of the MCP server"),
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key: str = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Get detailed information about a specific MCP server.
    
    Args:
        server_name: Name of the server to query
        mcp_client: MCP client manager instance
        api_key: Validated API key from header
        
    Returns:
        Detailed server information including available tools
        
    Raises:
        HTTPException: If server doesn't exist or is not accessible
    """
    try:
        # Get server configuration
        server = servers_config.get_server(server_name)
        if not server:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Server '{server_name}' not found in configuration"
            )
        
        # Get connection status
        is_connected = mcp_client.is_connected(server_name)
        
        # Try to get tools list if server is enabled
        tools = []
        tools_available = 0
        if server.enabled:
            try:
                tools = await mcp_client.list_tools(server_name)
                tools_available = len(tools)
            except Exception as e:
                logger.warning(f"Could not retrieve tools from '{server_name}': {e}")
        
        return {
            "success": True,
            "server": {
                "name": server.name,
                "url": server.url,
                "type": server.type,
                "description": server.description,
                "timeout": server.timeout,
                "enabled": server.enabled,
                "connected": is_connected,
                "tools_available": tools_available,
                "tools": [tool["name"] for tool in tools]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error getting server details for '{server_name}': {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )

