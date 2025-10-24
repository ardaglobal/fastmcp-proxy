# MCP Proxy Server

API Gateway for the Arda Insights FastMCP Server, providing REST endpoints for frontend applications and external services.

## Architecture

```
Frontend Chatbot → REST API (Proxy Server) → FastMCP Python Client → arda-insights MCP Server
                    [API Key Auth]           [HTTP Transport]      [https://arda-insights.fastmcp.app/mcp]
```

## Features

- 🚀 **FastAPI** - Modern, async web framework with auto-generated OpenAPI docs
- 🔐 **API Key Authentication** - Secure access control via `X-API-Key` header
- 🔌 **FastMCP Client** - Direct integration with FastMCP Python Client
- 🌐 **CORS Support** - Configured for frontend applications
- 📊 **Health Checks** - Monitor proxy and MCP server connectivity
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
cp .env.example .env
# Edit .env with your settings
```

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

```bash
curl http://localhost:8000/health/mcp
```

### Tool Operations

All tool endpoints require authentication via `X-API-Key` header.

#### `GET /api/v1/tools/list`
List all available tools from the MCP server.

```bash
curl -H "X-API-Key: your-api-key" \
  http://localhost:8000/api/v1/tools/list
```

#### `POST /api/v1/tools/call`
Call a specific tool with arguments.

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

#### `POST /api/v1/tools/batch`
Execute multiple tool calls in sequence.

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

## Frontend Integration

### JavaScript/TypeScript Example

```javascript
const API_BASE = 'http://localhost:8000';
const API_KEY = 'your-api-key';

// List available tools
async function listTools() {
  const response = await fetch(`${API_BASE}/api/v1/tools/list`, {
    headers: { 'X-API-Key': API_KEY }
  });
  return response.json();
}

// Call a tool
async function callTool(toolName, args) {
  const response = await fetch(`${API_BASE}/api/v1/tools/call`, {
    method: 'POST',
    headers: {
      'X-API-Key': API_KEY,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      tool_name: toolName,
      arguments: args
    })
  });
  return response.json();
}

// Example usage
const result = await callTool('semantic_search', {
  query: 'authentication logic',
  collection_name: 'arda_code_rust'
});
console.log(result);
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_NAME` | Application name | "MCP Proxy Server" |
| `APP_VERSION` | Application version | "0.1.0" |
| `DEBUG` | Enable debug mode | false |
| `MCP_SERVER_URL` | MCP server endpoint | "https://arda-insights.fastmcp.app/mcp" |
| `MCP_TIMEOUT` | MCP request timeout (seconds) | 30.0 |
| `API_KEYS` | Comma-separated valid API keys | "dev-key-123" |
| `CORS_ORIGINS` | Comma-separated allowed origins | "http://localhost:3000,http://localhost:5173" |
| `LOG_LEVEL` | Logging level | "INFO" |

### API Key Management

For development, use the default key in `.env`:
```
API_KEYS="dev-key-123"
```

For production, generate secure API keys:
```
API_KEYS="prod-key-abc123xyz,partner-key-def456uvw"
```

## Docker Deployment

### Build Image

```bash
docker build -t mcp-proxy-server .
```

### Run Container

```bash
docker run -d \
  --name mcp-proxy \
  -p 8000:8000 \
  -e MCP_SERVER_URL="https://arda-insights.fastmcp.app/mcp" \
  -e API_KEYS="your-secure-api-key" \
  -e CORS_ORIGINS="https://yourdomain.com" \
  mcp-proxy-server
```

### Docker Compose

```yaml
version: '3.8'

services:
  mcp-proxy:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MCP_SERVER_URL=https://arda-insights.fastmcp.app/mcp
      - API_KEYS=your-secure-api-key
      - CORS_ORIGINS=https://yourdomain.com
      - LOG_LEVEL=INFO
    restart: unless-stopped
```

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

### Connection Errors

If you see "MCP server is unreachable":
1. Check `MCP_SERVER_URL` is correct
2. Verify network connectivity to the MCP server
3. Check MCP server is running: `curl https://arda-insights.fastmcp.app/mcp`

### Authentication Errors

If you get 401 Unauthorized:
1. Ensure `X-API-Key` header is included in requests
2. Verify the API key matches one in `API_KEYS` environment variable
3. Check for typos or extra whitespace in the key

### CORS Errors

If frontend gets CORS errors:
1. Add your frontend URL to `CORS_ORIGINS`
2. Ensure the origin URL matches exactly (including protocol and port)
3. Restart the server after updating environment variables

## Future Enhancements

- [ ] Resource and Prompt endpoints (full MCP protocol support)
- [ ] JWT token validation alongside API keys
- [ ] WebSocket support for streaming responses
- [ ] Request caching for repeated queries
- [ ] Multi-tenant API key management with database
- [ ] Rate limiting and quotas per API key
- [ ] Metrics dashboard (Prometheus/Grafana)
- [ ] Request/response logging to database
- [ ] Admin API for key management

## License

Internal use - Arda Global

## Support

For issues or questions, contact the Arda Global development team.

