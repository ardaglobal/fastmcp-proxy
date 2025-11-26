"""FastMCP client wrapper with connection lifecycle management."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
from fastmcp import Client
from app.config import settings, servers_config, ServerConfig

logger = logging.getLogger(__name__)


class MCPClientManager:
    """
    Singleton manager for multiple FastMCP client connections.
    
    Handles connection lifecycle, reconnection, and error handling for multiple MCP servers.
    """
    
    _instance: Optional["MCPClientManager"] = None
    _lock = asyncio.Lock()
    
    def __init__(self):
        """Initialize the MCP client manager."""
        self.clients: Dict[str, Optional[Client]] = {}
        self._connected: Dict[str, bool] = {}
        self._connection_locks: Dict[str, asyncio.Lock] = {}
        
        # Initialize connection tracking for all configured servers
        for server in servers_config.servers:
            self.clients[server.name] = None
            self._connected[server.name] = False
            self._connection_locks[server.name] = asyncio.Lock()
        
    @classmethod
    async def get_instance(cls) -> "MCPClientManager":
        """Get or create the singleton instance."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
    
    def _get_server_config(self, server_name: Optional[str] = None) -> ServerConfig:
        """
        Get server configuration by name.
        
        Args:
            server_name: Name of the server (required)
            
        Returns:
            ServerConfig for the requested server
            
        Raises:
            ValueError: If server_name is None, doesn't exist, or is disabled
        """
        if server_name is None:
            raise ValueError("server_name is required")
        
        server = servers_config.get_server(server_name)
        if not server:
            raise ValueError(f"Server '{server_name}' not found in configuration")
        
        if not server.enabled:
            raise ValueError(f"Server '{server_name}' is disabled")
        
        return server
    
    async def connect(self, server_name: Optional[str] = None) -> None:
        """
        Establish connection to MCP server(s).
        
        Args:
            server_name: Specific server to connect to, or None to connect all enabled servers
        """
        if server_name:
            # Connect to specific server
            await self._connect_server(server_name)
        else:
            # Connect to all enabled servers
            for server in servers_config.get_enabled_servers():
                try:
                    await self._connect_server(server.name)
                except Exception as e:
                    logger.error(f"Failed to connect to server '{server.name}': {e}")
    
    async def _connect_server(self, server_name: str) -> None:
        """
        Connect to a specific server.

        Args:
            server_name: Name of the server to connect to
        """
        server = self._get_server_config(server_name)

        # Fast path: check if already connected without acquiring lock
        # This prevents lock contention under high concurrency
        if self._connected.get(server_name) and self.clients.get(server_name):
            return

        # Slow path: acquire lock and double-check before connecting
        async with self._connection_locks[server_name]:
            # Double-check pattern: another coroutine may have connected while we waited
            if self._connected.get(server_name) and self.clients.get(server_name):
                return

            try:
                logger.info(f"Connecting to MCP server '{server_name}' at {server.url}")
                # Note: FastMCP Client manages httpx connection pooling internally.
                # The underlying httpx client uses keep-alive by default, which reuses
                # TCP connections and reduces latency. Connection pool size is controlled
                # by httpx defaults (100 connections, 20 per host).
                self.clients[server_name] = Client(
                    server.url,
                    timeout=server.timeout
                )
                await self.clients[server_name].__aenter__()
                self._connected[server_name] = True
                logger.info(f"Successfully connected to MCP server '{server_name}'")
            except Exception as e:
                logger.error(f"Failed to connect to MCP server '{server_name}': {e}")
                self._connected[server_name] = False
                raise
    
    async def disconnect(self, server_name: Optional[str] = None) -> None:
        """
        Disconnect from MCP server(s).
        
        Args:
            server_name: Specific server to disconnect from, or None to disconnect all
        """
        if server_name:
            # Disconnect from specific server
            await self._disconnect_server(server_name)
        else:
            # Disconnect from all connected servers
            for name in list(self.clients.keys()):
                if self._connected.get(name):
                    try:
                        await self._disconnect_server(name)
                    except Exception as e:
                        logger.error(f"Error disconnecting from '{name}': {e}")
    
    async def _disconnect_server(self, server_name: str) -> None:
        """
        Disconnect from a specific server.
        
        Args:
            server_name: Name of the server to disconnect from
        """
        if server_name not in self._connection_locks:
            return
            
        async with self._connection_locks[server_name]:
            if self.clients.get(server_name) and self._connected.get(server_name):
                try:
                    await self.clients[server_name].__aexit__(None, None, None)
                    logger.info(f"Disconnected from MCP server '{server_name}'")
                except Exception as e:
                    logger.error(f"Error during disconnect from '{server_name}': {e}")
                finally:
                    self._connected[server_name] = False
                    self.clients[server_name] = None
    
    async def ensure_connected(self, server_name: str) -> None:
        """
        Ensure client is connected, reconnect if necessary.

        This method is optimized with a lock-free fast path in _connect_server,
        so calling it frequently has minimal overhead under normal operation.

        Args:
            server_name: Server to ensure connection for (required)
        """
        # Note: _connect_server implements double-checked locking with a fast path
        # that avoids lock contention when already connected
        if not self._connected.get(server_name) or not self.clients.get(server_name):
            await self._connect_server(server_name)
    
    def get_client(self, server_name: str) -> Client:
        """
        Get the client for a specific server.
        
        Args:
            server_name: Name of the server (required)
            
        Returns:
            Client instance for the server
            
        Raises:
            RuntimeError: If client is not connected
        """
        client = self.clients.get(server_name)
        if not client or not self._connected.get(server_name):
            raise RuntimeError(f"MCP client for '{server_name}' not connected")
        
        return client
    
    async def ping(self, server_name: str) -> bool:
        """
        Ping the MCP server to check connectivity.
        
        Args:
            server_name: Server to ping (required)
        
        Returns:
            True if server is reachable, False otherwise
        """
        try:
            await self.ensure_connected(server_name)
            client = self.get_client(server_name)
            await client.ping()
            return True
        except Exception as e:
            logger.error(f"Ping failed for '{server_name}': {e}")
            if server_name in self._connected:
                self._connected[server_name] = False
        return False
    
    async def list_tools(self, server_name: str) -> List[Dict[str, Any]]:
        """
        List all available tools from MCP server.
        
        Args:
            server_name: Server to list tools from (required)
        
        Returns:
            List of tool definitions
        """
        await self.ensure_connected(server_name)
        client = self.get_client(server_name)
        
        try:
            tools = await client.list_tools()
            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                }
                for tool in tools
            ]
        except Exception as e:
            logger.error(f"Failed to list tools from '{server_name}': {e}")
            raise
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any], server_name: str) -> Any:
        """
        Call a tool on the MCP server with timeout protection.

        Args:
            tool_name: Name of the tool to call
            arguments: Tool arguments
            server_name: Server to call tool on (required)

        Returns:
            Tool execution result

        Raises:
            asyncio.TimeoutError: If tool execution exceeds configured timeout
        """
        await self.ensure_connected(server_name)
        client = self.get_client(server_name)
        server_config = self._get_server_config(server_name)

        try:
            # Use DEBUG level for high-frequency logging to reduce I/O overhead
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"Calling tool '{tool_name}' on server '{server_name}' with arguments: {arguments}")

            # Apply per-tool timeout to prevent hung requests
            result = await asyncio.wait_for(
                client.call_tool(tool_name, arguments),
                timeout=server_config.tool_timeout
            )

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

        except asyncio.TimeoutError:
            logger.error(f"Tool call '{tool_name}' on '{server_name}' timed out after {server_config.tool_timeout}s")
            raise
        except Exception as e:
            logger.error(f"Tool call '{tool_name}' failed on '{server_name}': {e}")
            raise
    
    async def list_resources(self, server_name: str) -> List[Dict[str, Any]]:
        """
        List all available resources from MCP server.
        
        Args:
            server_name: Server to list resources from (required)
        
        Returns:
            List of resource definitions
        """
        await self.ensure_connected(server_name)
        client = self.get_client(server_name)
        
        try:
            resources = await client.list_resources()
            return [
                {
                    "uri": resource.uri,
                    "name": resource.name,
                    "description": resource.description,
                    "mimeType": resource.mimeType
                }
                for resource in resources
            ]
        except Exception as e:
            logger.error(f"Failed to list resources from '{server_name}': {e}")
            raise
    
    async def list_prompts(self, server_name: str) -> List[Dict[str, Any]]:
        """
        List all available prompts from MCP server.
        
        Args:
            server_name: Server to list prompts from (required)
        
        Returns:
            List of prompt definitions
        """
        await self.ensure_connected(server_name)
        client = self.get_client(server_name)
        
        try:
            prompts = await client.list_prompts()
            return [
                {
                    "name": prompt.name,
                    "description": prompt.description,
                    "arguments": [
                        {
                            "name": arg.name,
                            "description": arg.description,
                            "required": arg.required
                        }
                        for arg in (prompt.arguments or [])
                    ]
                }
                for prompt in prompts
            ]
        except Exception as e:
            logger.error(f"Failed to list prompts from '{server_name}': {e}")
            raise
    
    async def get_prompt(self, prompt_name: str, arguments: Dict[str, str], server_name: str) -> Any:
        """
        Get a prompt from the MCP server.
        
        Args:
            prompt_name: Name of the prompt to get
            arguments: Prompt arguments (must be string values)
            server_name: Server to get prompt from (required)
            
        Returns:
            Prompt result with messages and metadata
        """
        await self.ensure_connected(server_name)
        client = self.get_client(server_name)
        
        try:
            logger.info(f"Getting prompt '{prompt_name}' on server '{server_name}' with arguments: {arguments}")
            result = await client.get_prompt(prompt_name, arguments)
            
            # Extract messages from the result
            messages = []
            if hasattr(result, 'messages') and result.messages:
                for msg in result.messages:
                    message_dict = {
                        "role": msg.role
                    }
                    if hasattr(msg, 'content'):
                        if hasattr(msg.content, 'type'):
                            # Single content item
                            if hasattr(msg.content, 'text'):
                                message_dict["content"] = msg.content.text
                            else:
                                message_dict["content"] = str(msg.content)
                        else:
                            # Could be a list or string
                            if isinstance(msg.content, str):
                                message_dict["content"] = msg.content
                            elif isinstance(msg.content, list):
                                message_dict["content"] = [
                                    item.text if hasattr(item, 'text') else str(item)
                                    for item in msg.content
                                ]
                            else:
                                message_dict["content"] = str(msg.content)
                    messages.append(message_dict)
            
            return {
                "description": result.description if hasattr(result, 'description') else None,
                "messages": messages
            }
            
        except Exception as e:
            logger.error(f"Get prompt failed on '{server_name}': {e}")
            raise
    
    def is_connected(self, server_name: str) -> bool:
        """
        Check if a server is currently connected.
        
        Args:
            server_name: Server to check (required)
        
        Returns:
            True if connected, False otherwise
        """
        return self._connected.get(server_name, False)
    
    def get_all_server_statuses(self) -> Dict[str, Dict[str, Any]]:
        """
        Get connection status for all configured servers.
        
        Returns:
            Dictionary mapping server names to their status info
        """
        statuses = {}
        for server in servers_config.servers:
            statuses[server.name] = {
                "url": server.url,
                "type": server.type,
                "description": server.description,
                "enabled": server.enabled,
                "connected": self._connected.get(server.name, False)
            }
        return statuses


# Dependency for FastAPI routes
async def get_mcp_client() -> MCPClientManager:
    """
    FastAPI dependency to get MCP client manager.
    
    Returns:
        MCPClientManager instance
    """
    return await MCPClientManager.get_instance()

