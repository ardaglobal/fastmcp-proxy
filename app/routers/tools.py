"""Tool operation endpoints."""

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
    server_name: str | None = Field(None, description="MCP server to call (uses default if not specified)")


class ToolCallResponse(BaseModel):
    """Response model for tool call results."""
    
    success: bool = Field(..., description="Whether the tool call succeeded")
    tool_name: str = Field(..., description="Name of the tool that was called")
    server_name: str = Field(..., description="MCP server that handled the request")
    result: Any = Field(None, description="Tool execution result")
    error: str | None = Field(None, description="Error message if call failed")


class BatchToolCallRequest(BaseModel):
    """Request model for batch tool calls."""
    
    calls: List[ToolCallRequest] = Field(..., description="List of tool calls to execute")
    server_name: str | None = Field(None, description="MCP server to use for all calls (uses default if not specified)")


@router.get("/list")
async def list_tools(
    server_name: str | None = None,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all available tools from the MCP server.
    
    Args:
        server_name: Optional MCP server name (uses default if not specified)
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        List of available tools with their schemas
        
    Raises:
        HTTPException: If listing tools fails or access is denied
    """
    try:
        # Resolve actual server name
        actual_server_name = server_name or mcp_client._get_server_config(server_name).name
        
        # Validate server access
        if not api_key_config.has_access_to_server(actual_server_name):
            from app.config import servers_config
            all_server_names = [s.name for s in servers_config.servers]
            allowed = api_key_config.get_allowed_servers_list(all_server_names)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. API key '{api_key_config.name}' does not have access to server '{actual_server_name}'",
                headers={
                    "X-Allowed-Servers": ",".join(allowed),
                    "X-Requested-Server": actual_server_name
                }
            )
        
        tools = await mcp_client.list_tools(server_name)
        return {
            "success": True,
            "server_name": actual_server_name,
            "count": len(tools),
            "tools": tools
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
        request: Tool call request with tool name, arguments, and optional server name
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        Tool execution result
        
    Raises:
        HTTPException: If tool call fails or access is denied
    """
    try:
        server_name = request.server_name
        actual_server = server_name or mcp_client._get_server_config(server_name).name
        
        # Validate server access
        if not api_key_config.has_access_to_server(actual_server):
            from app.config import servers_config
            all_server_names = [s.name for s in servers_config.servers]
            allowed = api_key_config.get_allowed_servers_list(all_server_names)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. API key '{api_key_config.name}' does not have access to server '{actual_server}'",
                headers={
                    "X-Allowed-Servers": ",".join(allowed),
                    "X-Requested-Server": actual_server
                }
            )
        
        logger.info(f"Calling tool '{request.tool_name}' on server '{actual_server}' (API key: {api_key_config.name})")
        result = await mcp_client.call_tool(request.tool_name, request.arguments, server_name)
        
        return ToolCallResponse(
            success=True,
            tool_name=request.tool_name,
            server_name=actual_server,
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
    Execute multiple tool calls in sequence.
    
    Args:
        request: Batch request with multiple tool calls and optional server name
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        Results for all tool calls
    """
    results = []
    
    for call in request.calls:
        try:
            # Use call-specific server_name, or fallback to batch request server_name
            server_name = call.server_name or request.server_name
            actual_server = server_name or mcp_client._get_server_config(server_name).name
            
            # Validate server access for each call
            if not api_key_config.has_access_to_server(actual_server):
                from app.config import servers_config
                all_server_names = [s.name for s in servers_config.servers]
                allowed = api_key_config.get_allowed_servers_list(all_server_names)
                results.append({
                    "success": False,
                    "tool_name": call.tool_name,
                    "server_name": actual_server,
                    "error": f"Access denied. API key '{api_key_config.name}' does not have access to server '{actual_server}'"
                })
                continue
            
            result = await mcp_client.call_tool(call.tool_name, call.arguments, server_name)
            results.append({
                "success": True,
                "tool_name": call.tool_name,
                "server_name": actual_server,
                "result": result
            })
        except Exception as e:
            logger.error(f"Batch tool call failed for {call.tool_name}: {e}")
            results.append({
                "success": False,
                "tool_name": call.tool_name,
                "server_name": call.server_name or request.server_name,
                "error": str(e)
            })
    
    successful = sum(1 for r in results if r["success"])
    
    return {
        "success": successful == len(results),
        "total": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "results": results
    }

