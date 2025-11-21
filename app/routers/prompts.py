"""Prompt operation endpoints."""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.mcp_client import MCPClientManager, get_mcp_client
from app.auth import verify_api_key
from app.config import ApiKeyConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/prompts", tags=["prompts"])


class PromptGetRequest(BaseModel):
    """Request model for getting a prompt."""
    
    prompt_name: str = Field(..., description="Name of the prompt to get")
    arguments: Dict[str, str] = Field(default_factory=dict, description="Prompt arguments (string values only)")
    server_name: str = Field(..., description="MCP server to get prompt from (required)")


class PromptGetResponse(BaseModel):
    """Response model for prompt get results."""
    
    success: bool = Field(..., description="Whether the prompt get succeeded")
    prompt_name: str = Field(..., description="Name of the prompt that was retrieved")
    server_name: str = Field(..., description="MCP server that handled the request")
    result: Any = Field(None, description="Prompt result with messages")
    error: str | None = Field(None, description="Error message if get failed")


class BatchPromptGetRequest(BaseModel):
    """Request model for batch prompt gets."""
    
    calls: List[PromptGetRequest] = Field(..., description="List of prompt gets to execute (each must specify server_name)")


@router.get("/list")
async def list_prompts(
    server_name: str | None = None,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    List all available prompts from MCP server(s).
    
    Args:
        server_name: Optional MCP server name. If not specified, lists prompts from ALL accessible servers.
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        If server_name provided: List of prompts from that server
        If server_name is None: Prompts grouped by server for all accessible servers
        
    Raises:
        HTTPException: If listing prompts fails or access is denied
    """
    try:
        from app.config import servers_config
        
        # If server_name provided, list prompts from that specific server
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
            
            prompts = await mcp_client.list_prompts(server_name)
            return {
                "success": True,
                "server_name": server_name,
                "count": len(prompts),
                "prompts": prompts
            }
        
        # If server_name is None, list prompts from ALL accessible servers
        all_server_names = [s.name for s in servers_config.servers]
        allowed_server_names = api_key_config.get_allowed_servers_list(all_server_names)
        
        servers_with_prompts = {}
        total_prompts = 0
        
        for srv_name in allowed_server_names:
            server = servers_config.get_server(srv_name)
            if server and server.enabled:
                try:
                    prompts = await mcp_client.list_prompts(srv_name)
                    servers_with_prompts[srv_name] = {
                        "count": len(prompts),
                        "prompts": prompts
                    }
                    total_prompts += len(prompts)
                except Exception as e:
                    logger.warning(f"Failed to list prompts from '{srv_name}': {e}")
                    servers_with_prompts[srv_name] = {
                        "count": 0,
                        "prompts": [],
                        "error": str(e)
                    }
        
        return {
            "success": True,
            "servers": servers_with_prompts,
            "total_servers": len(servers_with_prompts),
            "total_prompts": total_prompts
        }
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error listing prompts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/get")
async def get_prompt(
    request: PromptGetRequest,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> PromptGetResponse:
    """
    Get a specific prompt from the MCP server.
    
    Args:
        request: Prompt get request with prompt name, arguments, and required server name
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        Prompt result with messages
        
    Raises:
        HTTPException: If prompt get fails or access is denied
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
        
        logger.info(f"Getting prompt '{request.prompt_name}' on server '{server_name}' (API key: {api_key_config.name})")
        result = await mcp_client.get_prompt(request.prompt_name, request.arguments, server_name)
        
        return PromptGetResponse(
            success=True,
            prompt_name=request.prompt_name,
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
        logger.error(f"Unexpected error getting prompt: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/batch")
async def batch_get_prompts(
    request: BatchPromptGetRequest,
    mcp_client: MCPClientManager = Depends(get_mcp_client),
    api_key_config: ApiKeyConfig = Depends(verify_api_key)
) -> Dict[str, Any]:
    """
    Execute multiple prompt gets in sequence.
    
    Args:
        request: Batch request with multiple prompt gets (each must specify server_name)
        mcp_client: MCP client manager instance
        api_key_config: API key configuration from verify_api_key
        
    Returns:
        Results for all prompt gets
    """
    results = []
    
    for call in request.calls:
        try:
            # Each call must specify server_name (no fallback to batch request server_name)
            server_name = call.server_name
            
            if not server_name:
                results.append({
                    "success": False,
                    "prompt_name": call.prompt_name,
                    "server_name": None,
                    "error": "server_name is required for each prompt get"
                })
                continue
            
            # Validate server access for each call
            if not api_key_config.has_access_to_server(server_name):
                from app.config import servers_config
                all_server_names = [s.name for s in servers_config.servers]
                allowed = api_key_config.get_allowed_servers_list(all_server_names)
                results.append({
                    "success": False,
                    "prompt_name": call.prompt_name,
                    "server_name": server_name,
                    "error": f"Access denied. API key '{api_key_config.name}' does not have access to server '{server_name}'"
                })
                continue
            
            result = await mcp_client.get_prompt(call.prompt_name, call.arguments, server_name)
            results.append({
                "success": True,
                "prompt_name": call.prompt_name,
                "server_name": server_name,
                "result": result
            })
        except Exception as e:
            logger.error(f"Batch prompt get failed for {call.prompt_name}: {e}")
            results.append({
                "success": False,
                "prompt_name": call.prompt_name,
                "server_name": call.server_name,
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

