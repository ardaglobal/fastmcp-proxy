# FastMCP Proxy Helm Chart

A Helm chart for deploying FastMCP Proxy - an API Gateway for FastMCP Servers on Kubernetes.

## Overview

FastMCP Proxy is a FastAPI-based MCP (Model Context Protocol) proxy server that acts as an API gateway for multiple FastMCP servers. This Helm chart provides a production-ready deployment configuration with:

- Multi-server configuration support
- API key authentication
- CORS management
- Health monitoring
- Auto-scaling capabilities
- Security best practices

## Prerequisites

- Kubernetes 1.19+
- Helm 3.0+

## Installing the Chart

### Basic Installation

```bash
helm install my-mcp-proxy ./helm/fastmcp-proxy
```

### Installation with Custom Values

```bash
helm install my-mcp-proxy ./helm/fastmcp-proxy \
  --set auth.apiKeys[0]="your-secure-api-key" \
  --set cors.origins[0]="https://your-app.com"
```

### Installation from Values File

```bash
helm install my-mcp-proxy ./helm/fastmcp-proxy -f custom-values.yaml
```

## Configuration

### Core Application Settings

| Parameter | Description | Default |
|-----------|-------------|---------|
| `replicaCount` | Number of replicas | `2` |
| `image.repository` | Image repository | `ghcr.io/ardaglobal/fastmcp-proxy` |
| `image.tag` | Image tag | `latest` |
| `image.pullPolicy` | Image pull policy | `IfNotPresent` |
| `app.name` | Application name | `MCP Proxy Server` |
| `app.logLevel` | Log level | `INFO` |

### Authentication Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `auth.enabled` | Enable authentication | `true` |
| `auth.apiKeys` | List of API keys | `["change-me-api-key-1", "change-me-api-key-2"]` |
| `auth.existingSecret` | Use existing secret for API keys | `""` |

**Important**: Always change the default API keys in production!

### CORS Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `cors.origins` | Allowed origins (empty = blocks all) | `[]` |
| `cors.allowCredentials` | Allow credentials | `true` |
| `cors.allowMethods` | Allowed methods | `["*"]` |
| `cors.allowHeaders` | Allowed headers | `["*"]` |

**Security Note**: By default, CORS blocks all origins. Configure explicitly for your environment.

### MCP Servers Configuration

Configure the MCP servers your proxy will connect to:

```yaml
servers:
  config:
    servers:
      - name: my-server
        url: https://my-server.fastmcp.app/mcp
        type: production
        description: My production MCP server
        timeout: 30.0
        enabled: true
      - name: staging-server
        url: https://staging.fastmcp.app/mcp
        type: staging
        description: Staging MCP server
        timeout: 30.0
        enabled: true
    default_server: my-server
```

Alternatively, use an existing ConfigMap:

```yaml
servers:
  existingConfigMap: "my-servers-config"
```

### Service Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `service.type` | Service type | `ClusterIP` |
| `service.port` | Service port | `80` |
| `service.targetPort` | Container port | `8000` |

### Ingress Configuration

```yaml
ingress:
  enabled: true
  className: "nginx"
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
  hosts:
    - host: mcp-proxy.example.com
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: mcp-proxy-tls
      hosts:
        - mcp-proxy.example.com
```

### Autoscaling

```yaml
autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80
  targetMemoryUtilizationPercentage: 80
```

### Resource Limits

```yaml
resources:
  limits:
    cpu: 1000m
    memory: 512Mi
  requests:
    cpu: 250m
    memory: 256Mi
```

## Example Configurations

### Development Environment

```yaml
# dev-values.yaml
replicaCount: 1

auth:
  enabled: false  # Disable auth for dev

cors:
  origins: ["*"]  # Allow all origins for dev

servers:
  config:
    servers:
      - name: dev-server
        url: https://dev.fastmcp.app/mcp
        type: development
        description: Development server
        timeout: 30.0
        enabled: true
    default_server: dev-server

resources:
  requests:
    cpu: 100m
    memory: 128Mi
```

Deploy:
```bash
helm install dev-mcp-proxy ./helm/fastmcp-proxy -f dev-values.yaml
```

### Production Environment

```yaml
# prod-values.yaml
replicaCount: 3

auth:
  enabled: true
  apiKeys:
    - "prod-secure-key-1234567890"
    - "prod-backup-key-0987654321"

cors:
  origins:
    - "https://app.example.com"
    - "https://admin.example.com"

servers:
  config:
    servers:
      - name: prod-primary
        url: https://primary.fastmcp.app/mcp
        type: production
        description: Primary production server
        timeout: 30.0
        enabled: true
      - name: prod-backup
        url: https://backup.fastmcp.app/mcp
        type: production
        description: Backup production server
        timeout: 30.0
        enabled: true
    default_server: prod-primary

ingress:
  enabled: true
  className: "nginx"
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/rate-limit: "100"
  hosts:
    - host: mcp-proxy.example.com
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: mcp-proxy-tls
      hosts:
        - mcp-proxy.example.com

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70

podDisruptionBudget:
  enabled: true
  minAvailable: 2

resources:
  limits:
    cpu: 1000m
    memory: 512Mi
  requests:
    cpu: 250m
    memory: 256Mi
```

Deploy:
```bash
helm install prod-mcp-proxy ./helm/fastmcp-proxy -f prod-values.yaml
```

## Using Existing Secrets

For production deployments, manage API keys with external secret management:

```yaml
# Create secret externally
kubectl create secret generic mcp-api-keys \
  --from-literal=api-keys='["key1","key2"]'

# Reference in values
auth:
  existingSecret: "mcp-api-keys"
```

## Health Checks

The chart configures three types of probes:

- **Startup Probe**: Ensures the application starts successfully
- **Liveness Probe**: Restarts containers if the application becomes unresponsive
- **Readiness Probe**: Controls when pods receive traffic

All probes use the `/health` endpoint.

## Security Considerations

1. **API Keys**: Always change default API keys in production
2. **CORS**: Configure specific origins, avoid `["*"]` in production
3. **TLS**: Enable TLS/HTTPS via Ingress for production
4. **Secret Management**: Use external secret managers (e.g., Sealed Secrets, External Secrets Operator)
5. **Network Policies**: Consider implementing network policies for additional security
6. **Pod Security**: Chart includes security contexts with non-root user and read-only root filesystem

## Upgrading

```bash
# Upgrade with new values
helm upgrade my-mcp-proxy ./helm/fastmcp-proxy -f updated-values.yaml

# Upgrade with specific values
helm upgrade my-mcp-proxy ./helm/fastmcp-proxy \
  --set image.tag="v1.2.0" \
  --reuse-values
```

## Uninstalling

```bash
helm uninstall my-mcp-proxy
```

## Troubleshooting

### Check Pod Status

```bash
kubectl get pods -l app.kubernetes.io/name=fastmcp-proxy
```

### View Logs

```bash
kubectl logs -l app.kubernetes.io/name=fastmcp-proxy -f
```

### Check Health

```bash
# Port forward
kubectl port-forward svc/my-mcp-proxy 8080:80

# Check health
curl http://localhost:8080/health
```

### Common Issues

1. **CORS Errors**: Ensure `cors.origins` includes your application's domain
2. **Authentication Failures**: Verify API keys are correctly configured
3. **Connection Failures**: Check that MCP server URLs in `servers.config` are accessible
4. **Pod CrashLoopBackOff**: Check logs for configuration errors

## API Endpoints

Once deployed, the following endpoints are available:

- `/` - Root endpoint with API information
- `/health` - Health check endpoint
- `/health/mcp` - MCP servers health status
- `/docs` - Interactive API documentation (Swagger UI)
- `/redoc` - ReDoc API documentation
- `/api/v1/servers/list` - List configured servers
- `/api/v1/tools/list` - List available tools
- `/api/v1/tools/call` - Execute tool calls

## Values Schema

For a complete list of all configurable parameters, see [values.yaml](values.yaml).

## Support

For issues and questions:
- GitHub Issues: [Create an issue](https://github.com/yourusername/fastmcp-proxy/issues)
- Documentation: See [project README](../../README.md)

## License

This chart is provided under the same license as the FastMCP Proxy application.
