# MCP Proxy Server

Multi-server API Gateway for FastMCP Servers, providing REST endpoints for frontend applications and external services to interact with multiple MCP servers.

## Architecture

```
Frontend Chatbot → REST API (Proxy Server) → FastMCP Python Client → Multiple MCP Servers
                    [API Key Auth]           [HTTP Transport]         [Configurable via YAML]
```

## Features

- 🚀 **FastAPI** - Modern, async web framework with auto-generated OpenAPI docs
- 🔐 **API Key Authentication** - Secure access control via `X-API-Key` header
- 🔌 **FastMCP Client** - Direct integration with FastMCP Python Client
- 🌐 **Multi-Server Support** - Connect to multiple MCP servers simultaneously
- ⚙️ **YAML Configuration** - Easy server management via `servers.yaml`
- 🎯 **Flexible Routing** - Choose server per request or use default
- 🌐 **CORS Support** - Configured for frontend applications
- 📊 **Health Checks** - Monitor proxy and all MCP server connectivity
- 🐳 **Docker Ready** - Containerized deployment
- 📝 **Full MCP Protocol** - Support for tools, resources, and prompts

## Quick Start

### Prerequisites

- Python 3.11+
- pip

### Installation

1. Clone the repository and navigate to the project directory:

```bash
cd /Users/sevey/Code/ardaglobal/mcp-proxy
```

2. Create a virtual environment:

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Configure environment variables:

```bash
# Copy example file
cp .env.example .env

# Edit .env with your settings (optional - defaults are provided)
# For quick development, the defaults work out of the box
```

**⚠️ Important:** CORS is **secure by default** (blocks all origins). You must set `CORS_ORIGINS` or you'll get CORS errors!

5. Run the server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The server will be available at `http://localhost:8000`

## API Documentation

Once running, access:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Health Checks

#### `GET /health`
Basic health check for the proxy server.

```bash
curl http://localhost:8000/health
```

#### `GET /health/mcp`
Detailed MCP server connectivity check.

**Check all enabled servers:**
```bash
curl http://localhost:8000/health/mcp
```

**Check specific server:**
```bash
curl "http://localhost:8000/health/mcp?server_name=arda-insights"
```

### Server Management

All server endpoints require authentication via `X-API-Key` header.

#### `GET /api/v1/servers/list`
List all configured MCP servers with their connection status.

**With authentication:**
```bash
curl -H "X-API-Key: your-api-key" \
  http://localhost:8000/api/v1/servers/list
```

**Without authentication (AUTH_ENABLED=false):**
```bash
curl http://localhost:8000/api/v1/servers/list
```

**Response:**
```json
{
  "success": true,
  "default_server": "arda-insights",
  "count": 2,
  "servers": [
    {
      "name": "arda-insights",
      "url": "https://arda-insights.fastmcp.app/mcp",
      "type": "production",
      "description": "Arda Global insights and analytics server",
      "enabled": true,
      "connected": true
    }
  ]
}
```

#### `GET /api/v1/servers/{server_name}`
Get detailed information about a specific MCP server including available tools.

```bash
curl -H "X-API-Key: your-api-key" \
  http://localhost:8000/api/v1/servers/arda-insights
```

### Tool Operations

All tool endpoints require authentication via `X-API-Key` header.

#### `GET /api/v1/tools/list`
List all available tools from an MCP server.

**List tools from default server:**
```bash
curl -H "X-API-Key: your-api-key" \
  http://localhost:8000/api/v1/tools/list
```

**List tools from specific server:**
```bash
curl -H "X-API-Key: your-api-key" \
  "http://localhost:8000/api/v1/tools/list?server_name=arda-insights"
```

#### `POST /api/v1/tools/call`
Call a specific tool with arguments on an MCP server.

**Call tool on default server:**
```bash
curl -X POST http://localhost:8000/api/v1/tools/call \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "tool_name": "semantic_search",
    "arguments": {
      "query": "authentication logic",
      "collection_name": "arda_code_rust",
      "limit": 10
    }
  }'
```

**Call tool on specific server:**
```bash
curl -X POST http://localhost:8000/api/v1/tools/call \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "tool_name": "semantic_search",
    "server_name": "arda-insights",
    "arguments": {
      "query": "authentication logic",
      "collection_name": "arda_code_rust",
      "limit": 10
    }
  }'
```

#### `POST /api/v1/tools/batch`
Execute multiple tool calls in sequence.

**Batch calls on default server:**
```bash
curl -X POST http://localhost:8000/api/v1/tools/batch \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "calls": [
      {
        "tool_name": "semantic_search",
        "arguments": {"query": "error handling"}
      },
      {
        "tool_name": "semantic_search",
        "arguments": {"query": "database queries"}
      }
    ]
  }'
```

**Batch calls with server selection:**
```bash
curl -X POST http://localhost:8000/api/v1/tools/batch \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "server_name": "arda-insights",
    "calls": [
      {
        "tool_name": "semantic_search",
        "arguments": {"query": "error handling"}
      },
      {
        "tool_name": "health_check",
        "server_name": "arda-dev",
        "arguments": {}
      }
    ]
  }'
```

**Note:** Individual calls can override the batch-level `server_name`.

## Frontend Integration

### JavaScript/TypeScript Example

```javascript
const API_BASE = 'http://localhost:8000';
const API_KEY = 'your-api-key';

// List available MCP servers
async function listServers() {
  const response = await fetch(`${API_BASE}/api/v1/servers/list`, {
    headers: { 'X-API-Key': API_KEY }
  });
  return response.json();
}

// List available tools from a server
async function listTools(serverName = null) {
  const url = serverName 
    ? `${API_BASE}/api/v1/tools/list?server_name=${serverName}`
    : `${API_BASE}/api/v1/tools/list`;
  
  const response = await fetch(url, {
    headers: { 'X-API-Key': API_KEY }
  });
  return response.json();
}

// Call a tool on a specific server
async function callTool(toolName, args, serverName = null) {
  const response = await fetch(`${API_BASE}/api/v1/tools/call`, {
    method: 'POST',
    headers: {
      'X-API-Key': API_KEY,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      tool_name: toolName,
      arguments: args,
      server_name: serverName  // Optional: uses default if not provided
    })
  });
  return response.json();
}

// Example usage

// List all servers
const servers = await listServers();
console.log('Available servers:', servers);

// Call tool on default server
const result1 = await callTool('semantic_search', {
  query: 'authentication logic',
  collection_name: 'arda_code_rust'
});
console.log('Result from default server:', result1);

// Call tool on specific server
const result2 = await callTool('semantic_search', {
  query: 'database queries',
  collection_name: 'arda_code_typescript'
}, 'arda-insights');
console.log('Result from arda-insights:', result2);
```

## Configuration

### Server Configuration (`servers.yaml`)

The proxy supports multiple MCP servers configured via a YAML file. Create or edit `servers.yaml` in the project root:

```yaml
# MCP Server Configuration
servers:
  - name: arda-insights
    url: https://arda-insights.fastmcp.app/mcp
    type: production
    description: Arda Global insights and analytics server
    timeout: 30.0
    enabled: true
  
  - name: arda-dev
    url: http://localhost:8001/mcp
    type: development
    description: Development MCP server for testing
    timeout: 30.0
    enabled: false
  
  - name: custom-mcp
    url: https://custom.example.com/mcp
    type: production
    description: Custom MCP server
    timeout: 45.0
    enabled: true

# Default server to use when no server_name is specified in requests
default_server: arda-insights
```

**Server Fields:**
- `name` - Unique identifier for the server (used in API requests)
- `url` - MCP server endpoint URL
- `type` - Server type (e.g., production, development, staging)
- `description` - Human-readable description
- `timeout` - Connection timeout in seconds
- `enabled` - Whether the server is active (disabled servers won't connect on startup)

**Default Server:**
When API requests don't specify a `server_name`, the proxy uses the server defined in `default_server`.

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_NAME` | Application name | "MCP Proxy Server" |
| `APP_VERSION` | Application version | "0.1.0" |
| `DEBUG` | Enable debug mode | false |
| `SERVERS_CONFIG_FILE` | Host path to servers YAML file (Docker only) | "./servers.yaml" |
| `SERVERS_CONFIG_PATH` | Container/app path to servers YAML config | "servers.yaml" |
| `AUTH_ENABLED` | Enable API key authentication | true |
| `API_KEYS` | Comma-separated valid API keys | "dev-key-123" |
| `CORS_ORIGINS` | Comma-separated allowed origins (use "*" for all origins) | [] (empty - blocks all) |
| `CORS_ALLOW_CREDENTIALS` | Allow credentials in CORS requests | true |
| `CORS_ALLOW_METHODS` | Allowed HTTP methods | "*" |
| `CORS_ALLOW_HEADERS` | Allowed HTTP headers | "*" |
| `LOG_LEVEL` | Logging level | "INFO" |

### API Key Management

#### Development Mode (Auth Disabled)

For quick local development, you can completely disable authentication:

```bash
# In .env or docker-compose.yml
AUTH_ENABLED=false
```

**⚠️ WARNING:** Only use this in local development! Never deploy to production with auth disabled.

When auth is disabled:
- No `X-API-Key` header required
- All endpoints are publicly accessible
- Startup logs will show: `⚠️  AUTHENTICATION IS DISABLED`
- Root endpoint (`/`) will show `"auth_enabled": false`

#### Development Mode (Auth Enabled)

For development with authentication, use the default key:
```bash
AUTH_ENABLED=true
API_KEYS="dev-key-123"
```

#### Production

For production, always enable authentication and use secure API keys:
```bash
AUTH_ENABLED=true
API_KEYS="prod-key-abc123xyz,partner-key-def456uvw"
```

## Docker Deployment

### Build Image

The Docker image is configuration-agnostic - `servers.yaml` is **not** built into the image. This makes the image portable and reusable across different environments.

```bash
docker build -t mcp-proxy-server .
```

### Run Container

**Important:** You must mount `servers.yaml` at runtime via volume mount:

```bash
docker run -d \
  --name mcp-proxy \
  -p 8000:8000 \
  -v $(pwd)/servers.yaml:/app/servers.yaml \
  -e AUTH_ENABLED=true \
  -e API_KEYS='["your-secure-api-key"]' \
  -e CORS_ORIGINS='["https://yourdomain.com"]' \
  mcp-proxy-server
```

**Note:** The container will fail to start if `servers.yaml` is not provided.

### Docker Compose

The included `docker-compose.yml` automatically mounts `servers.yaml` and uses environment variable substitution with sensible defaults.

**Benefits of Runtime Configuration:**
- ✅ **One image, multiple configs** - Use the same Docker image for dev/staging/prod
- ✅ **No rebuild needed** - Update servers without rebuilding the image
- ✅ **Configuration as code** - Keep `servers.yaml` in version control separate from the image
- ✅ **Easier CI/CD** - Build once, deploy everywhere with different configs

**Option 1: Use defaults (for development)**
```bash
docker-compose up -d
```

**Option 2: Override with environment variables**
```bash
# Set environment variables
export AUTH_ENABLED=true
export API_KEYS='["prod-key-abc","prod-key-xyz"]'
export LOG_LEVEL=DEBUG

# Start with your custom config
docker-compose up -d
```

**Option 3: Use .env file**
```bash
# Create .env file (docker-compose will automatically load it)
cat > .env << EOF
AUTH_ENABLED=true
API_KEYS=["prod-key-abc"]
CORS_ORIGINS=["https://yourdomain.com"]
LOG_LEVEL=WARNING
EOF

docker-compose up -d
```

**Option 4: Use custom servers config file**
```bash
# Use a different servers configuration file
export SERVERS_CONFIG_FILE=./config/production-servers.yaml
docker-compose up -d

# Or set in .env file
echo "SERVERS_CONFIG_FILE=./config/production-servers.yaml" >> .env
docker-compose up -d
```

The docker-compose.yml includes all available environment variables with defaults:
```yaml
version: '3.8'

services:
  mcp-proxy:
    build: .
    ports:
      - "8000:8000"
    volumes:
      # Both source and destination paths support environment variables
      - ${SERVERS_CONFIG_FILE:-./servers.yaml}:/app/${SERVERS_CONFIG_PATH:-servers.yaml}:ro
    environment:
      - APP_NAME=${APP_NAME:-MCP Proxy Server}
      - DEBUG=${DEBUG:-false}
      - SERVERS_CONFIG_PATH=${SERVERS_CONFIG_PATH:-servers.yaml}
      - AUTH_ENABLED=${AUTH_ENABLED:-false}
      - API_KEYS=${API_KEYS:-["dev-key-123"]}
      - CORS_ORIGINS=${CORS_ORIGINS:-["http://localhost:3000"]}
      - LOG_LEVEL=${LOG_LEVEL:-INFO}
    restart: unless-stopped
```

## Migration Guide

### Upgrading from Single-Server to Multi-Server

If you're upgrading from an older version that used `MCP_SERVER_URL` environment variable:

1. **Create `servers.yaml`** configuration file with your server(s):
   ```yaml
   servers:
     - name: my-server
       url: https://your-mcp-server.com/mcp  # Your old MCP_SERVER_URL value
       type: production
       description: My MCP server
       timeout: 30.0
       enabled: true
   
   default_server: my-server
   ```

2. **Remove old environment variables** from `.env`:
   - `MCP_SERVER_URL` (no longer used)
   - `MCP_TIMEOUT` (now configured per-server in `servers.yaml`)

3. **Update your API calls** (optional - backwards compatible):
   - Existing calls without `server_name` will use the default server
   - To specify a server, add `server_name` field to request body:
     ```json
     {
       "tool_name": "your_tool",
       "server_name": "my-server",
       "arguments": {...}
     }
     ```

4. **Test the migration**:
   ```bash
   # Check server configuration loaded correctly
   curl http://localhost:8000/
   
   # List configured servers
   curl -H "X-API-Key: your-key" http://localhost:8000/api/v1/servers/list
   
   # Health check
   curl http://localhost:8000/health/mcp
   ```

**Note:** The proxy is fully backwards compatible. Existing API clients will continue to work without modifications using the default server.

## Development

### Running Tests

```bash
# Install dev dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest
```

### Code Formatting

```bash
pip install black isort
black app/
isort app/
```

### Type Checking

```bash
pip install mypy
mypy app/
```

## Monitoring

### Logs

Application logs are written to stdout with structured formatting:

```
2024-01-01 12:00:00 - app.main - INFO - Starting MCP Proxy Server...
2024-01-01 12:00:01 - app.mcp_client - INFO - Connecting to MCP server at https://arda-insights.fastmcp.app/mcp
2024-01-01 12:00:02 - app.mcp_client - INFO - Successfully connected to MCP server
```

### Health Monitoring

Set up monitoring tools to periodically check:
- `GET /health` - Proxy server health
- `GET /health/mcp` - MCP server connectivity

## Troubleshooting

### Configuration Errors

If you see "Servers configuration file not found":
1. Ensure `servers.yaml` exists in the project root
2. Check the `SERVERS_CONFIG_PATH` environment variable points to the correct file
3. Verify the YAML syntax is correct

If you see "Server 'xxx' not found in configuration":
1. Check the server name in your `servers.yaml` file
2. Ensure the server name matches exactly (case-sensitive)
3. Verify the server is enabled (`enabled: true`)

### Connection Errors

If you see "MCP server is unreachable":
1. Check the server URL in `servers.yaml` is correct
2. Verify network connectivity to the MCP server
3. Check MCP server is running: `curl <server-url>`
4. Review server timeout settings in `servers.yaml`
5. Check logs for specific connection errors

If specific servers fail to connect on startup:
1. Check `/api/v1/servers/list` to see which servers are connected
2. Try health check for specific server: `/health/mcp?server_name=xxx`
3. Verify the server is enabled in `servers.yaml`
4. Check server logs for authentication or network issues

### Authentication Errors

If you get 401 Unauthorized:
1. Ensure `X-API-Key` header is included in requests
2. Verify the API key matches one in `API_KEYS` environment variable
3. Check for typos or extra whitespace in the key

### CORS Errors

The proxy is **secure by default** - if `CORS_ORIGINS` is not set, all origins are blocked. You must explicitly configure CORS:

**Development (permissive):**
```bash
CORS_ORIGINS=["*"]  # Explicitly allow all origins
```

**Production (recommended):**
```bash
CORS_ORIGINS=["https://yourdomain.com","https://app.yourdomain.com"]
```

**Default (secure):**
```bash
# CORS_ORIGINS not set or empty = all origins blocked
```

If frontend gets CORS errors:
1. Ensure `CORS_ORIGINS` is set (it defaults to empty/blocked)
2. Set to `["*"]` for development or specific origins for production
3. Ensure the origin URL matches exactly (including protocol and port)
4. Restart the server after updating environment variables

## Future Enhancements

- [ ] Resource and Prompt endpoints (full MCP protocol support)
- [ ] Dynamic server configuration (add/remove servers via API without restart)
- [ ] Server load balancing and failover
- [ ] Server health monitoring with automatic reconnection
- [ ] JWT token validation alongside API keys
- [ ] WebSocket support for streaming responses
- [ ] Request caching for repeated queries
- [ ] Multi-tenant API key management with database
- [ ] Rate limiting and quotas per API key and per server
- [ ] Metrics dashboard (Prometheus/Grafana) with per-server metrics
- [ ] Request/response logging to database
- [ ] Admin API for key and server management

## License

Internal use - Arda Global

## Support

For issues or questions, contact the Arda Global development team.

