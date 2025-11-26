"""Health check endpoints."""

import asyncio
import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.mcp_client import MCPClientManager, get_mcp_client
from app.config import settings, servers_config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    
    Returns:
        Server health status
    """
    return {
        "status": "healthy",
        "service": "MCP Proxy Server",
        "version": "0.1.0"
    }


@router.get("/mcp")
async def mcp_health_check(
    server_name: str | None = None,
    measure_rtt: bool = False,
    mcp_client: MCPClientManager = Depends(get_mcp_client)
) -> Dict[str, Any]:
    """
    Detailed MCP server connectivity check with optional RTT measurement.

    RTT (Round-Trip Time) measurement helps identify latency bottlenecks between
    the proxy and upstream MCP servers. This is isolated to health checks only
    and does not affect production tool execution paths.

    Args:
        server_name: Optional server name to check (checks all enabled servers if not specified)
        measure_rtt: If True, measures round-trip time to each server (default: False for zero overhead)
        mcp_client: MCP client manager instance

    Returns:
        MCP server health and connectivity status with optional RTT metrics

    Raises:
        HTTPException: If MCP server(s) are unreachable

    Example:
        GET /health/mcp?measure_rtt=true
        Response includes: "rtt_ms", "rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms"
    """
    try:
        if server_name:
            # Check specific server
            return await _check_single_server(server_name, mcp_client, measure_rtt)
        else:
            # Check all enabled servers
            return await _check_all_servers(mcp_client, measure_rtt)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MCP health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"MCP server health check failed: {str(e)}"
        )


async def _check_single_server(
    server_name: str,
    mcp_client: MCPClientManager,
    measure_rtt: bool = False
) -> Dict[str, Any]:
    """Check health of a single MCP server with optional RTT measurement."""
    import time

    server_config = servers_config.get_server(server_name)
    if not server_config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Server '{server_name}' not found in configuration"
        )

    if not server_config.enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Server '{server_name}' is disabled"
        )

    rtt_data = None
    if measure_rtt:
        # Measure RTT with multiple samples for accuracy
        rtt_samples = []
        for _ in range(5):  # 5 samples for statistical accuracy
            start = time.perf_counter()
            is_reachable = await mcp_client.ping(server_name)
            elapsed = time.perf_counter() - start

            if is_reachable:
                rtt_samples.append(elapsed * 1000)  # Convert to milliseconds

        if rtt_samples:
            rtt_samples.sort()
            rtt_data = {
                "rtt_ms": round(sum(rtt_samples) / len(rtt_samples), 2),  # Average
                "rtt_min_ms": round(min(rtt_samples), 2),
                "rtt_max_ms": round(max(rtt_samples), 2),
                "rtt_p50_ms": round(rtt_samples[len(rtt_samples) // 2], 2),  # Median
                "rtt_p95_ms": round(rtt_samples[int(len(rtt_samples) * 0.95)], 2),
                "samples": len(rtt_samples)
            }
    else:
        # Normal ping without timing (fast path)
        is_reachable = await mcp_client.ping(server_name)

    if not is_reachable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"MCP server '{server_name}' is unreachable"
        )

    # Get list of available tools
    tools = await mcp_client.list_tools(server_name)

    result = {
        "status": "healthy",
        "server_name": server_name,
        "server_url": server_config.url,
        "server_type": server_config.type,
        "connected": mcp_client.is_connected(server_name),
        "tools_available": len(tools),
        "tools": [tool["name"] for tool in tools]
    }

    # Only include RTT data if measurement was requested
    if rtt_data:
        result["rtt"] = rtt_data

    return result


async def _check_all_servers(mcp_client: MCPClientManager, measure_rtt: bool = False) -> Dict[str, Any]:
    """Check health of all enabled MCP servers in parallel with optional RTT measurement."""
    import time
    enabled_servers = servers_config.get_enabled_servers()

    async def check_single_server(server):
        """Check health of a single server with timeout protection and optional RTT."""
        try:
            # Apply per-server timeout to prevent slow servers from blocking health checks
            async with asyncio.timeout(5.0):
                rtt_data = None

                if measure_rtt:
                    # Measure RTT with multiple samples
                    rtt_samples = []
                    for _ in range(3):  # 3 samples for multi-server (faster than single-server check)
                        start = time.perf_counter()
                        is_reachable = await mcp_client.ping(server.name)
                        elapsed = time.perf_counter() - start

                        if is_reachable:
                            rtt_samples.append(elapsed * 1000)  # Convert to ms

                    if rtt_samples:
                        rtt_samples.sort()
                        rtt_data = {
                            "rtt_ms": round(sum(rtt_samples) / len(rtt_samples), 2),
                            "rtt_min_ms": round(min(rtt_samples), 2),
                            "rtt_max_ms": round(max(rtt_samples), 2),
                            "samples": len(rtt_samples)
                        }
                        is_reachable = True  # We already know it's reachable from samples
                    else:
                        is_reachable = False
                else:
                    # Fast path: single ping without timing
                    is_reachable = await mcp_client.ping(server.name)

                tools_count = 0
                if is_reachable:
                    try:
                        tools = await mcp_client.list_tools(server.name)
                        tools_count = len(tools)
                    except Exception as e:
                        logger.warning(f"Could not list tools for '{server.name}': {e}")

                result = {
                    "name": server.name,
                    "url": server.url,
                    "type": server.type,
                    "status": "healthy" if is_reachable else "unreachable",
                    "connected": mcp_client.is_connected(server.name),
                    "tools_available": tools_count,
                    "healthy": is_reachable
                }

                if rtt_data:
                    result["rtt"] = rtt_data

                return result

        except asyncio.TimeoutError:
            logger.warning(f"Health check timed out for '{server.name}'")
            return {
                "name": server.name,
                "url": server.url,
                "type": server.type,
                "status": "timeout",
                "connected": False,
                "error": "Health check timed out after 5 seconds",
                "healthy": False
            }
        except Exception as e:
            logger.error(f"Health check failed for '{server.name}': {e}")
            return {
                "name": server.name,
                "url": server.url,
                "type": server.type,
                "status": "error",
                "connected": False,
                "error": str(e),
                "healthy": False
            }

    # Execute health checks for all servers in parallel
    server_statuses = await asyncio.gather(
        *[check_single_server(server) for server in enabled_servers],
        return_exceptions=False  # Exceptions handled within check_single_server
    )

    # Check if all servers are healthy
    all_healthy = all(status.get("healthy", False) for status in server_statuses)

    # Remove the 'healthy' flag from response (internal use only)
    for status in server_statuses:
        status.pop("healthy", None)

    if not all_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="One or more MCP servers are unhealthy"
        )

    result = {
        "status": "healthy",
        "servers_checked": len(server_statuses),
        "servers": list(server_statuses)
    }

    # Add aggregate RTT statistics if measurement was requested
    if measure_rtt:
        all_rtt_values = []
        for status in server_statuses:
            if "rtt" in status:
                all_rtt_values.append(status["rtt"]["rtt_ms"])

        if all_rtt_values:
            result["aggregate_rtt"] = {
                "avg_rtt_ms": round(sum(all_rtt_values) / len(all_rtt_values), 2),
                "min_rtt_ms": round(min(all_rtt_values), 2),
                "max_rtt_ms": round(max(all_rtt_values), 2),
                "servers_measured": len(all_rtt_values)
            }

    return result

