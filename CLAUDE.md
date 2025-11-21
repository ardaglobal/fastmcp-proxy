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

# Generate a new secure API key
make generate-api-key
```

## Architecture

This is a **FastAPI-based MCP (Model Context Protocol) proxy server** that acts as an API gateway for multiple FastMCP servers. Key architectural components:

### Core Structure
- **app/main.py** - FastAPI application with CORS, authentication, and lifespan management
- **app/config.py** - Pydantic settings and YAML-based server configuration management
- **app/mcp_client.py** - MCPClientManager singleton for managing connections to multiple MCP servers
- **app/auth.py** - API key authentication middleware
- **app/routers/** - API endpoints (health, servers, tools, prompts)

### Multi-Server Architecture
- **servers.yaml** - Configuration for multiple MCP servers with connection settings
- **api-keys.yaml** - YAML-based API key configuration with per-key server access control
- **Default server concept** - Fallback when no specific server is requested
- **Per-request server selection** - API calls can target specific servers via `server_name` parameter

### Key Features
- **Authentication** - X-API-Key header validation with scoped server access (can be disabled for development)
- **CORS Management** - Secure by default (blocks all origins unless explicitly configured)
- **Health Monitoring** - Endpoint to check proxy and individual MCP server status
- **Batch Operations** - Execute multiple tool/prompt calls in sequence
- **Auto-reconnection** - MCP clients reconnect automatically on failure
- **Full MCP Protocol** - Support for tools (actions) and prompts (message templates)

## Configuration Management

### Environment Variables
Critical settings loaded from environment or .env file:
- `AUTH_ENABLED` - Toggle authentication (default: true)
- `CORS_ORIGINS` - JSON array of allowed origins (empty = blocked)
- `SERVERS_CONFIG_PATH` - Path to servers.yaml (default: "servers.yaml")
- `API_KEYS_CONFIG_PATH` - Path to api-keys.yaml (default: "api-keys.yaml")
- `LOG_LEVEL` - Logging level (default: "INFO")
  - When set to "DEBUG", detailed error messages are returned in API responses

### servers.yaml Structure
```yaml
servers:
  - name: server-name
    url: https://server.url/mcp
    type: production/staging/development
    description: Human-readable description
    enabled: true/false
    timeout: 30.0
```

**Note:** There is no default server concept. All tool calls must specify the target server explicitly.

### api-keys.yaml Structure
```yaml
api_keys:
  # The key name is the actual API key value (e.g., ardamcp_550e8400-...)
  
  # Approach 1: Whitelist specific servers (allowed_servers)
  your-api-key-here:
    name: "human-readable-name"
    description: "Purpose of this key"
    allowed_servers:
      - server-name-1
      - server-name-2
    created_at: "2025-01-15"
  
  # Approach 2: Wildcard access to all servers
  admin-key:
    name: "admin-key"
    description: "Full access to all servers"
    allowed_servers: "*"
    created_at: "2025-01-15"
  
  # Approach 3: Blacklist specific servers (disallowed_servers)
  # Grants access to all servers EXCEPT those listed
  restricted-key:
    name: "restricted-key"
    description: "Access to all servers except production"
    disallowed_servers:
      - production-server
      - sensitive-server
    created_at: "2025-01-15"
```

**Important**: 
- `api-keys.yaml` is git-ignored to prevent committing sensitive keys
- Use `api-keys.yaml.example` as a template
- Generate new API keys with `make generate-api-key`
- Each key uses EITHER `allowed_servers` OR `disallowed_servers` (not both):
  - `allowed_servers`: Whitelist approach - only listed servers are accessible
  - `disallowed_servers`: Blacklist approach - all servers except listed ones are accessible
- Use `"*"` with `allowed_servers` for full access to all servers

## API Patterns

### Authentication
All `/api/v1/*` endpoints require `X-API-Key` header unless `AUTH_ENABLED=false`

**API Key Authorization**:
- Each API key in `api-keys.yaml` can be restricted to specific servers using two approaches:
  - **Whitelist** (`allowed_servers`): Explicitly list which servers the key can access
  - **Blacklist** (`disallowed_servers`): Block access to specific servers, allow all others
- Keys with `allowed_servers: "*"` have access to all servers
- Requests are validated against the key's access configuration
- Attempting to access an unauthorized server returns a 403 Forbidden error

### Server Targeting
API requests must specify the target server explicitly:
- **Tool calls** (POST `/api/v1/tools/call`): `server_name` is required in request body
- **Batch tool calls** (POST `/api/v1/tools/batch`): Each call must include `server_name`
- **Tool listing** (GET `/api/v1/tools/list`):
  - If `server_name` query parameter provided: Returns tools from that specific server
  - If `server_name` omitted: Returns tools from ALL servers accessible to the API key, grouped by server
- **Prompt gets** (POST `/api/v1/prompts/get`): `server_name` is required in request body
- **Batch prompt gets** (POST `/api/v1/prompts/batch`): Each call must include `server_name`
- **Prompt listing** (GET `/api/v1/prompts/list`):
  - If `server_name` query parameter provided: Returns prompts from that specific server
  - If `server_name` omitted: Returns prompts from ALL servers accessible to the API key, grouped by server

### Tools vs Prompts
- **Tools** (`/api/v1/tools/*`) - Execute actions (search, API calls, computations) and return results
  - Arguments can be any type (strings, numbers, objects, arrays)
  - Used for performing operations
- **Prompts** (`/api/v1/prompts/*`) - Return pre-defined message templates for structuring LLM conversations
  - Arguments must be strings only (per MCP protocol specification)
  - Used for generating conversation starters or structured prompts

### Error Handling
- Global exception handler provides detailed errors when `LOG_LEVEL=DEBUG`
- MCP client connection errors handled gracefully with auto-reconnection
- Configuration validation on startup prevents invalid server configs

## Development Notes

- **FastMCP Integration** - Uses fastmcp==2.4.0 client library for MCP protocol communication
- **Async Architecture** - Full async/await pattern with asynccontextmanager for app lifespan
- **Docker-First Deployment** - Configuration mounted at runtime, not baked into image
- **CORS Security** - Secure by default, must explicitly configure allowed origins
- **Connection Pooling** - MCPClientManager singleton maintains persistent connections