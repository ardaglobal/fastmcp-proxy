"""Server management endpoints."""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Path
from app.mcp_client import MCPClientManager, get_mcp_client
from app.config import servers_config, ApiKeyConfig
from app.auth import verify_api_key

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/servers", tags=["servers"])


@router.get("/discovery")
async def discover_servers(
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Discover which MCP servers are accessible with the current API key.
    
    This endpoint returns the list of servers that the authenticated API key
    has permission to access, along with server details.
    
    Args:
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        List of accessible servers with their details
    """
    try:
        # Get all configured server names
        all_server_names = [s.name for s in servers_config.servers]
        
        # Get list of allowed servers for this API key
        allowed_server_names = api_key_config.get_allowed_servers_list(all_server_names)
        
        # Get details for each allowed server
        allowed_servers = []
        for server_name in allowed_server_names:
            server = servers_config.get_server(server_name)
            if server and server.enabled:
                allowed_servers.append({
                    "name": server.name,
                    "type": server.type,
                    "description": server.description,
                    "enabled": server.enabled
                })
        
        return {
            "success": True,
            "api_key_name": api_key_config.name,
            "api_key_description": api_key_config.description,
            "allowed_servers": allowed_servers,
            "server_count": len(allowed_servers)
        }
    except Exception as e:
        logger.error(f"Error in server discovery: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Server discovery failed: {str(e)}"
        )


@router.get("/list")
async def list_servers(
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all accessible MCP servers with their connection status.
    
    Only returns servers that the API key has permission to access.
    
    Args:
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        List of accessible servers with status information
    """
    try:
        # Get all server statuses
        all_statuses = mcp_client.get_all_server_statuses()
        
        # Get list of allowed servers for this API key
        all_server_names = [s.name for s in servers_config.servers]
        allowed_server_names = api_key_config.get_allowed_servers_list(all_server_names)
        
        # Filter to only include accessible servers
        accessible_servers = [
            {
                "name": name,
                **info
            }
            for name, info in all_statuses.items()
            if name in allowed_server_names
        ]
        
        return {
            "success": True,
            "default_server": servers_config.default_server,
            "count": len(accessible_servers),
            "servers": accessible_servers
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
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Get detailed information about a specific MCP server.
    
    Args:
        server_name: Name of the server to query
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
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
        
        # Check if API key has access to this server
        if not api_key_config.has_access_to_server(server_name):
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

