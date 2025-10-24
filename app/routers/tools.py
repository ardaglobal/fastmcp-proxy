"""Tool operation endpoints."""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.mcp_client import MCPClientManager, get_mcp_client
from app.auth import verify_api_key
from fastmcp.exceptions import MCPError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tools", tags=["tools"])


class ToolCallRequest(BaseModel):
    """Request model for calling a tool."""
    
    tool_name: str = Field(..., description="Name of the tool to call")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Tool arguments")


class ToolCallResponse(BaseModel):
    """Response model for tool call results."""
    
    success: bool = Field(..., description="Whether the tool call succeeded")
    tool_name: str = Field(..., description="Name of the tool that was called")
    result: Any = Field(None, description="Tool execution result")
    error: str | None = Field(None, description="Error message if call failed")


class BatchToolCallRequest(BaseModel):
    """Request model for batch tool calls."""
    
    calls: List[ToolCallRequest] = Field(..., description="List of tool calls to execute")


@router.get("/list")
async def list_tools(
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key: str = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all available tools from the MCP server.
    
    Args:
        mcp_client: MCP client manager instance
        api_key: Validated API key from header
        
    Returns:
        List of available tools with their schemas
        
    Raises:
        HTTPException: If listing tools fails
    """
    try:
        tools = await mcp_client.list_tools()
        return {
            "success": True,
            "count": len(tools),
            "tools": tools
        }
    except MCPError as e:
        logger.error(f"Failed to list tools: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list tools: {str(e)}"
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
    api_key: str = Depends(verify_api_key)
) -> ToolCallResponse:
    """
    Call a specific tool on the MCP server.
    
    Args:
        request: Tool call request with tool name and arguments
        mcp_client: MCP client manager instance
        api_key: Validated API key from header
        
    Returns:
        Tool execution result
        
    Raises:
        HTTPException: If tool call fails
    """
    try:
        logger.info(f"Calling tool: {request.tool_name}")
        result = await mcp_client.call_tool(request.tool_name, request.arguments)
        
        return ToolCallResponse(
            success=True,
            tool_name=request.tool_name,
            result=result
        )
        
    except MCPError as e:
        logger.error(f"Tool call failed: {e}")
        # Check if it's a "tool not found" error
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Tool '{request.tool_name}' not found"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Tool call failed: {str(e)}"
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
    api_key: str = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Execute multiple tool calls in sequence.
    
    Args:
        request: Batch request with multiple tool calls
        mcp_client: MCP client manager instance
        api_key: Validated API key from header
        
    Returns:
        Results for all tool calls
    """
    results = []
    
    for call in request.calls:
        try:
            result = await mcp_client.call_tool(call.tool_name, call.arguments)
            results.append({
                "success": True,
                "tool_name": call.tool_name,
                "result": result
            })
        except Exception as e:
            logger.error(f"Batch tool call failed for {call.tool_name}: {e}")
            results.append({
                "success": False,
                "tool_name": call.tool_name,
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

