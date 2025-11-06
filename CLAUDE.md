# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Local Development
```bash
# Install dependencies
pip install -r requirements.txt

# Run server in development mode
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Development with Docker
make dev
# or
docker compose up --build
```

### Testing & Quality
```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest

# Code formatting
pip install black isort
black app/
isort app/

# Type checking
pip install mypy
mypy app/
```

### Docker Operations
```bash
# Build image
make build

# Build and push to registry
make build-push

# Clean up containers
make clean
```

## Architecture

This is a **FastAPI-based MCP (Model Context Protocol) proxy server** that acts as an API gateway for multiple FastMCP servers. Key architectural components:

### Core Structure
- **app/main.py** - FastAPI application with CORS, authentication, and lifespan management
- **app/config.py** - Pydantic settings and YAML-based server configuration management
- **app/mcp_client.py** - MCPClientManager singleton for managing connections to multiple MCP servers
- **app/auth.py** - API key authentication middleware
- **app/routers/** - API endpoints (health, servers, tools)

### Multi-Server Architecture
- **servers.yaml** - Configuration for multiple MCP servers with connection settings
- **Default server concept** - Fallback when no specific server is requested
- **Per-request server selection** - API calls can target specific servers via `server_name` parameter

### Key Features
- **Authentication** - X-API-Key header validation (can be disabled for development)
- **CORS Management** - Secure by default (blocks all origins unless explicitly configured)
- **Health Monitoring** - Endpoint to check proxy and individual MCP server status
- **Batch Operations** - Execute multiple tool calls in sequence
- **Auto-reconnection** - MCP clients reconnect automatically on failure

## Configuration Management

### Environment Variables
Critical settings loaded from environment or .env file:
- `AUTH_ENABLED` - Toggle authentication (default: true)
- `API_KEYS` - JSON array of valid API keys
- `CORS_ORIGINS` - JSON array of allowed origins (empty = blocked)
- `SERVERS_CONFIG_PATH` - Path to servers.yaml (default: "servers.yaml")
- `LOG_LEVEL` - Logging level (default: "INFO")

### servers.yaml Structure
```yaml
servers:
  - name: server-name
    url: https://server.url/mcp
    type: production/staging/development
    enabled: true/false
    timeout: 30.0
default_server: server-name
```

## API Patterns

### Authentication
All `/api/v1/*` endpoints require `X-API-Key` header unless `AUTH_ENABLED=false`

### Server Targeting
API requests can specify target server via:
- Request body: `"server_name": "target-server"`
- Query parameter: `?server_name=target-server`
- Fallback to default server if not specified

### Error Handling
- Global exception handler in app/main.py:139
- MCP client connection errors handled gracefully with auto-reconnection
- Configuration validation on startup prevents invalid server configs

## Development Notes

- **FastMCP Integration** - Uses fastmcp==2.4.0 client library for MCP protocol communication
- **Async Architecture** - Full async/await pattern with asynccontextmanager for app lifespan
- **Docker-First Deployment** - Configuration mounted at runtime, not baked into image
- **CORS Security** - Secure by default, must explicitly configure allowed origins
- **Connection Pooling** - MCPClientManager singleton maintains persistent connections