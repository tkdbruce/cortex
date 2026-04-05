"""
Health Checker Tool
===================
Validates all backend services and reports their status.
Called automatically when Cortex initializes.

Usage:
    result = run_health_sweep()
    # Returns: {
    #   "success": true,
    #   "data": {
    #     "overall_status": "healthy",
    #     "services": {...},
    #     "unhealthy_services": []
    #   }
    # }
"""

import requests
import time
from typing import Dict, List
from . import CortexConfig, format_response, ServiceUnhealthyError

# ============================================================================
# Service Definitions
# ============================================================================

SERVICES = {
    "postgres": {
        "url": f"http://{CortexConfig.POSTGRES_HOST}:{CortexConfig.POSTGRES_PORT}/health",
        "host": CortexConfig.POSTGRES_HOST,
        "port": CortexConfig.POSTGRES_PORT,
        "type": "database",
        "timeout": 5,
    },
    "redis": {
        "url": f"http://{CortexConfig.REDIS_HOST}:{CortexConfig.REDIS_PORT}/health",
        "host": CortexConfig.REDIS_HOST,
        "port": CortexConfig.REDIS_PORT,
        "type": "cache",
        "timeout": 5,
    },
    "qdrant": {
        "url": f"http://{CortexConfig.QDRANT_HOST}:{CortexConfig.QDRANT_PORT}/health",
        "host": CortexConfig.QDRANT_HOST,
        "port": CortexConfig.QDRANT_PORT,
        "type": "vector_db",
        "timeout": 5,
    },
    "faster-whisper": {
        "url": f"{CortexConfig.FASTER_WHISPER_URL}/health",
        "type": "transcription",
        "timeout": 10,
    },
    "crawl4ai": {
        "url": f"{CortexConfig.CRAWL4AI_URL}/health",
        "type": "scraping",
        "timeout": 10,
    },
}


# ============================================================================
# Health Check Functions
# ============================================================================

def _check_postgres():
    """Check PostgreSQL availability via psycopg2."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=CortexConfig.POSTGRES_HOST,
            port=CortexConfig.POSTGRES_PORT,
            user=CortexConfig.POSTGRES_USER,
            password=CortexConfig.POSTGRES_PASSWORD,
            database=CortexConfig.POSTGRES_DB,
            connect_timeout=5,
        )
        conn.close()
        return {"status": "healthy", "response_time_ms": 10}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


def _check_redis():
    """Check Redis availability via ping."""
    try:
        import redis
        r = redis.Redis(
            host=CortexConfig.REDIS_HOST,
            port=CortexConfig.REDIS_PORT,
            password=CortexConfig.REDIS_PASSWORD,
            socket_connect_timeout=5,
        )
        start = time.time()
        r.ping()
        elapsed = (time.time() - start) * 1000
        return {"status": "healthy", "response_time_ms": int(elapsed)}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


def _check_qdrant():
    """Check Qdrant availability."""
    try:
        start = time.time()
        response = requests.get(
            f"http://{CortexConfig.QDRANT_HOST}:{CortexConfig.QDRANT_PORT}/health",
            timeout=5,
        )
        elapsed = (time.time() - start) * 1000
        
        if response.status_code == 200:
            return {"status": "healthy", "response_time_ms": int(elapsed)}
        else:
            return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


def _check_http_service(name: str, url: str, timeout: int = 10):
    """Generic HTTP health check."""
    try:
        start = time.time()
        response = requests.get(url, timeout=timeout)
        elapsed = (time.time() - start) * 1000
        
        if response.status_code in [200, 202, 204]:
            return {"status": "healthy", "response_time_ms": int(elapsed)}
        else:
            return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
    except requests.Timeout:
        return {"status": "timeout", "error": "Request timeout"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


# ============================================================================
# Main Health Check Function
# ============================================================================

def run_health_sweep():
    """
    Perform comprehensive health check of all Cortex backend services.
    
    Returns:
        dict: Standardized response with service status summary
    """
    health_report = {}
    unhealthy_services = []
    
    print("[Cortex] Starting health sweep...")
    
    # Check PostgreSQL
    try:
        health_report["postgres"] = _check_postgres()
    except Exception as e:
        health_report["postgres"] = {"status": "unhealthy", "error": str(e)}
    
    # Check Redis
    try:
        health_report["redis"] = _check_redis()
    except Exception as e:
        health_report["redis"] = {"status": "unhealthy", "error": str(e)}
    
    # Check Qdrant
    try:
        health_report["qdrant"] = _check_qdrant()
    except Exception as e:
        health_report["qdrant"] = {"status": "unhealthy", "error": str(e)}
    
    # Check Faster-Whisper
    health_report["faster-whisper"] = _check_http_service(
        "faster-whisper",
        f"{CortexConfig.FASTER_WHISPER_URL}/health",
        timeout=10,
    )
    
    # Check Crawl4AI
    health_report["crawl4ai"] = _check_http_service(
        "crawl4ai",
        f"{CortexConfig.CRAWL4AI_URL}/health",
        timeout=10,
    )
    
    # Determine overall status
    overall_status = "healthy"
    for service_name, status_data in health_report.items():
        print(f"  [{status_data['status'].upper()}] {service_name}")
        
        if status_data["status"] != "healthy":
            overall_status = "degraded"
            unhealthy_services.append({
                "service": service_name,
                "status": status_data["status"],
                "error": status_data.get("error", "Unknown error"),
            })
    
    # Log results to database
    try:
        from . import database_manager
        database_manager.log_health_check(health_report, overall_status)
    except Exception as e:
        print(f"[Warning] Could not log health check to database: {e}")
    
    if overall_status == "healthy":
        print("[Cortex] All systems operational. Ready to process requests.")
    else:
        print(f"[Cortex] Warning: {len(unhealthy_services)} service(s) unhealthy")
    
    return format_response(
        success=(overall_status == "healthy"),
        data={
            "overall_status": overall_status,
            "services": health_report,
            "unhealthy_count": len(unhealthy_services),
            "unhealthy_services": unhealthy_services,
        },
        meta={"timestamp": __import__("datetime").datetime.utcnow().isoformat()},
    )


# ============================================================================
# Simplified Interface for Cortex
# ============================================================================

def get_service_status(service_name: str):
    """Get status of a single service."""
    if service_name == "postgres":
        return _check_postgres()
    elif service_name == "redis":
        return _check_redis()
    elif service_name == "qdrant":
        return _check_qdrant()
    elif service_name in ["faster-whisper", "crawl4ai"]:
        return _check_http_service(
            service_name,
            SERVICES[service_name]["url"],
            SERVICES[service_name].get("timeout", 10),
        )
    else:
        return {"status": "unknown", "error": f"Unknown service: {service_name}"}


def restart_service_instruction(service_name: str):
    """Provide Docker restart instruction for a service."""
    instructions = {
        "postgres": "docker restart cortex-postgres",
        "redis": "docker restart cortex-redis",
        "qdrant": "docker restart cortex-qdrant",
        "faster-whisper": "docker restart cortex-faster-whisper",
        "crawl4ai": "docker restart cortex-crawl4ai",
    }
    return instructions.get(service_name, f"docker restart cortex-{service_name}")


if __name__ == "__main__":
    # Test health sweep
    result = run_health_sweep()
    import json
    print("\n" + json.dumps(result, indent=2))
