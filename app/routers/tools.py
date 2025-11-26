"""Tool operation endpoints."""

import asyncio
import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.mcp_client import MCPClientManager, get_mcp_client
from app.auth import verify_api_key
from app.config import ApiKeyConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tools", tags=["tools"])


class ToolCallRequest(BaseModel):
    """Request model for calling a tool."""
    
    tool_name: str = Field(..., description="Name of the tool to call")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Tool arguments")
    server_name: str = Field(..., description="MCP server to call (required)")


class ToolCallResponse(BaseModel):
    """Response model for tool call results."""
    
    success: bool = Field(..., description="Whether the tool call succeeded")
    tool_name: str = Field(..., description="Name of the tool that was called")
    server_name: str = Field(..., description="MCP server that handled the request")
    result: Any = Field(None, description="Tool execution result")
    error: str | None = Field(None, description="Error message if call failed")


class BatchToolCallRequest(BaseModel):
    """Request model for batch tool calls."""
    
    calls: List[ToolCallRequest] = Field(..., description="List of tool calls to execute (each must specify server_name)")


@router.get("/list")
async def list_tools(
    server_name: str | None = None,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all available tools from MCP server(s).
    
    Args:
        server_name: Optional MCP server name. If not specified, lists tools from ALL accessible servers.
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        If server_name provided: List of tools from that server
        If server_name is None: Tools grouped by server for all accessible servers
        
    Raises:
        HTTPException: If listing tools fails or access is denied
    """
    try:
        from app.config import servers_config
        
        # If server_name provided, list tools from that specific server
        if server_name is not None:
            # Validate server access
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
            
            tools = await mcp_client.list_tools(server_name)
            return {
                "success": True,
                "server_name": server_name,
                "count": len(tools),
                "tools": tools
            }
        
        # If server_name is None, list tools from ALL accessible servers
        all_server_names = [s.name for s in servers_config.servers]
        allowed_server_names = api_key_config.get_allowed_servers_list(all_server_names)
        
        servers_with_tools = {}
        total_tools = 0
        
        for srv_name in allowed_server_names:
            server = servers_config.get_server(srv_name)
            if server and server.enabled:
                try:
                    tools = await mcp_client.list_tools(srv_name)
                    servers_with_tools[srv_name] = {
                        "count": len(tools),
                        "tools": tools
                    }
                    total_tools += len(tools)
                except Exception as e:
                    logger.warning(f"Failed to list tools from '{srv_name}': {e}")
                    servers_with_tools[srv_name] = {
                        "count": 0,
                        "tools": [],
                        "error": str(e)
                    }
        
        return {
            "success": True,
            "servers": servers_with_tools,
            "total_servers": len(servers_with_tools),
            "total_tools": total_tools
        }
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error listing tools: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/call")
async def call_tool(
    request: ToolCallRequest,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> ToolCallResponse:
    """
    Call a specific tool on the MCP server.
    
    Args:
        request: Tool call request with tool name, arguments, and required server name
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        Tool execution result
        
    Raises:
        HTTPException: If tool call fails or access is denied
    """
    try:
        server_name = request.server_name
        
        # Validate server access
        if not api_key_config.has_access_to_server(server_name):
            from app.config import servers_config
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
        
        logger.info(f"Calling tool '{request.tool_name}' on server '{server_name}' (API key: {api_key_config.name})")
        result = await mcp_client.call_tool(request.tool_name, request.arguments, server_name)
        
        return ToolCallResponse(
            success=True,
            tool_name=request.tool_name,
            server_name=server_name,
            result=result
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error calling tool: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/batch")
async def batch_call_tools(
    request: BatchToolCallRequest,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Execute multiple tool calls in parallel for improved performance.

    Args:
        request: Batch request with multiple tool calls (each must specify server_name)
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key

    Returns:
        Results for all tool calls
    """
    async def execute_single_call(call: ToolCallRequest) -> Dict[str, Any]:
        """Execute a single tool call with API key validation and return formatted result."""
        try:
            # Each call must specify server_name (no fallback)
            server_name = call.server_name

            if not server_name:
                return {
                    "success": False,
                    "tool_name": call.tool_name,
                    "server_name": None,
                    "error": "server_name is required for each tool call"
                }

            # Validate server access for each call
            if not api_key_config.has_access_to_server(server_name):
                from app.config import servers_config
                all_server_names = [s.name for s in servers_config.servers]
                allowed = api_key_config.get_allowed_servers_list(all_server_names)
                return {
                    "success": False,
                    "tool_name": call.tool_name,
                    "server_name": server_name,
                    "error": f"Access denied. API key '{api_key_config.name}' does not have access to server '{server_name}'"
                }

            result = await mcp_client.call_tool(call.tool_name, call.arguments, server_name)
            return {
                "success": True,
                "tool_name": call.tool_name,
                "server_name": server_name,
                "result": result
            }
        except Exception as e:
            logger.error(f"Batch tool call failed for {call.tool_name}: {e}")
            return {
                "success": False,
                "tool_name": call.tool_name,
                "server_name": call.server_name,
                "error": str(e)
            }

    # Execute all tool calls in parallel using asyncio.gather for improved performance
    results = await asyncio.gather(
        *[execute_single_call(call) for call in request.calls],
        return_exceptions=False  # Exceptions are handled within execute_single_call
    )

    successful = sum(1 for r in results if r["success"])

    return {
        "success": successful == len(results),
        "total": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "results": list(results)
    }

