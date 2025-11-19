"""FastAPI application initialization and configuration."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings, servers_config, api_keys_config
from app.mcp_client import MCPClientManager
from app.routers import health, tools, servers

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    
    Handles startup and shutdown tasks:
    - Connect to all enabled MCP servers on startup
    - Disconnect on shutdown
    """
    # Startup
    logger.info("Starting MCP Proxy Server...")
    logger.info(f"Configured servers: {[s.name for s in servers_config.servers]}")
    logger.info(f"Default server: {servers_config.default_server}")
    
    # Log authentication status
    if not settings.auth_enabled:
        logger.warning("⚠️  ⚠️  ⚠️  AUTHENTICATION IS DISABLED - FOR DEVELOPMENT ONLY ⚠️  ⚠️  ⚠️")
    else:
        # Log API key configuration details
        yaml_keys_count = len(api_keys_config)
        
        if yaml_keys_count > 0:
            logger.info(f"Authentication enabled with {yaml_keys_count} API key(s) from YAML configuration")
            # Log key names (not the actual keys!)
            for key_config in api_keys_config.values():
                if key_config.disallowed_servers is not None:
                    server_access = f"all servers except {len(key_config.disallowed_servers)} blocked"
                elif key_config.allowed_servers == "*":
                    server_access = "all servers"
                elif isinstance(key_config.allowed_servers, list):
                    server_access = f"{len(key_config.allowed_servers)} server(s)"
                else:
                    server_access = "unknown"
                logger.info(f"  - {key_config.name}: access to {server_access}")
        else:
            logger.warning("⚠️  No API keys configured - authentication will fail for all requests ⚠️")
    
    # Log CORS status
    if not settings.cors_origins:
        logger.warning("⚠️  CORS_ORIGINS not configured - all origins blocked ⚠️")
    elif "*" in settings.cors_origins:
        logger.warning("⚠️  CORS set to allow all origins (*) - FOR DEVELOPMENT ONLY ⚠️")
    else:
        logger.info(f"CORS allowed origins: {settings.cors_origins}")
    
    try:
        mcp_client = await MCPClientManager.get_instance()
        # Connect to all enabled servers
        await mcp_client.connect()
        
        # Log connection status for each server
        for server in servers_config.get_enabled_servers():
            is_connected = mcp_client.is_connected(server.name)
            status = "connected" if is_connected else "failed"
            logger.info(f"Server '{server.name}': {status}")
        
        logger.info("MCP Proxy startup complete")
    except Exception as e:
        logger.error(f"Failed to connect MCP clients on startup: {e}")
        # Continue anyway - clients will auto-reconnect on first request
    
    yield
    
    # Shutdown
    logger.info("Shutting down MCP Proxy Server...")
    try:
        mcp_client = await MCPClientManager.get_instance()
        await mcp_client.disconnect()
        logger.info("All MCP clients disconnected successfully")
    except Exception as e:
        logger.error(f"Error disconnecting MCP clients: {e}")


# Initialize FastAPI app
app = FastAPI(
    title="MCP Proxy Server",
    version="0.1.0",
    description="API Gateway for FastMCP Server",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

# Include routers
app.include_router(health.router)
app.include_router(tools.router)
app.include_router(servers.router)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "MCP Proxy Server",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "auth_enabled": settings.auth_enabled,
        "default_server": servers_config.default_server,
        "configured_servers": [
            {
                "name": server.name,
                "type": server.type,
                "enabled": server.enabled
            }
            for server in servers_config.servers
        ],
        "endpoints": {
            "servers": "/api/v1/servers/list",
            "tools": "/api/v1/tools/list",
            "health": "/health/mcp"
        }
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Handle uncaught exceptions."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "error": str(exc) if settings.log_level.upper() == "DEBUG" else "An unexpected error occurred"
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000
    )

