"""FastMCP client wrapper with connection lifecycle management."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
from fastmcp import Client
from fastmcp.exceptions import MCPError
from app.config import settings

logger = logging.getLogger(__name__)


class MCPClientManager:
    """
    Singleton manager for FastMCP client connections.
    
    Handles connection lifecycle, reconnection, and error handling.
    """
    
    _instance: Optional["MCPClientManager"] = None
    _lock = asyncio.Lock()
    
    def __init__(self):
        """Initialize the MCP client manager."""
        self.client: Optional[Client] = None
        self._connected: bool = False
        self._connection_lock = asyncio.Lock()
        
    @classmethod
    async def get_instance(cls) -> "MCPClientManager":
        """Get or create the singleton instance."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
    
    async def connect(self) -> None:
        """Establish connection to MCP server."""
        async with self._connection_lock:
            if self._connected and self.client:
                return
            
            try:
                logger.info(f"Connecting to MCP server at {settings.mcp_server_url}")
                self.client = Client(
                    settings.mcp_server_url,
                    timeout=settings.mcp_timeout
                )
                await self.client.__aenter__()
                self._connected = True
                logger.info("Successfully connected to MCP server")
            except Exception as e:
                logger.error(f"Failed to connect to MCP server: {e}")
                self._connected = False
                raise
    
    async def disconnect(self) -> None:
        """Disconnect from MCP server."""
        async with self._connection_lock:
            if self.client and self._connected:
                try:
                    await self.client.__aexit__(None, None, None)
                    logger.info("Disconnected from MCP server")
                except Exception as e:
                    logger.error(f"Error during disconnect: {e}")
                finally:
                    self._connected = False
                    self.client = None
    
    async def ensure_connected(self) -> None:
        """Ensure client is connected, reconnect if necessary."""
        if not self._connected or not self.client:
            await self.connect()
    
    async def ping(self) -> bool:
        """
        Ping the MCP server to check connectivity.
        
        Returns:
            True if server is reachable, False otherwise
        """
        try:
            await self.ensure_connected()
            if self.client:
                await self.client.ping()
                return True
        except Exception as e:
            logger.error(f"Ping failed: {e}")
            self._connected = False
        return False
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        List all available tools from MCP server.
        
        Returns:
            List of tool definitions
        """
        await self.ensure_connected()
        if not self.client:
            raise RuntimeError("MCP client not connected")
        
        try:
            tools = await self.client.list_tools()
            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                }
                for tool in tools
            ]
        except MCPError as e:
            logger.error(f"Failed to list tools: {e}")
            raise
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """
        Call a tool on the MCP server.
        
        Args:
            tool_name: Name of the tool to call
            arguments: Tool arguments
            
        Returns:
            Tool execution result
        """
        await self.ensure_connected()
        if not self.client:
            raise RuntimeError("MCP client not connected")
        
        try:
            logger.info(f"Calling tool: {tool_name} with arguments: {arguments}")
            result = await self.client.call_tool(tool_name, arguments)
            
            # Extract the actual data from the result
            if hasattr(result, 'content') and result.content:
                # Return the first content item's text or data
                content_item = result.content[0]
                if hasattr(content_item, 'text'):
                    return {"result": content_item.text}
                elif hasattr(content_item, 'data'):
                    return {"result": content_item.data}
            
            # Fallback: return the whole result
            return {"result": str(result)}
            
        except MCPError as e:
            logger.error(f"Tool call failed: {e}")
            raise
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """
        List all available resources from MCP server.
        
        Returns:
            List of resource definitions
        """
        await self.ensure_connected()
        if not self.client:
            raise RuntimeError("MCP client not connected")
        
        try:
            resources = await self.client.list_resources()
            return [
                {
                    "uri": resource.uri,
                    "name": resource.name,
                    "description": resource.description,
                    "mimeType": resource.mimeType
                }
                for resource in resources
            ]
        except MCPError as e:
            logger.error(f"Failed to list resources: {e}")
            raise
    
    @property
    def is_connected(self) -> bool:
        """Check if client is currently connected."""
        return self._connected


# Dependency for FastAPI routes
async def get_mcp_client() -> MCPClientManager:
    """
    FastAPI dependency to get MCP client manager.
    
    Returns:
        MCPClientManager instance
    """
    return await MCPClientManager.get_instance()

