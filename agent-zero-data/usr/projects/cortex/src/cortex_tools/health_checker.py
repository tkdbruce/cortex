import requests
import time
import json
import os
import socket

SERVICES = {
    "postgres": {"host": os.getenv("POSTGRES_HOST", "cortex-postgres"), "port": 5432, "path": None},
    "redis": {"host": os.getenv("REDIS_HOST", "cortex-redis"), "port": 6379, "path": None},
    "qdrant": {"host": os.getenv("QDRANT_HOST", "cortex-qdrant"), "port": 6333, "path": "/"},
    "crawl4ai": {"host": os.getenv("CRAWL4AI_HOST", "cortex-crawl4ai"), "port": 11235, "path": "/health"},
    "faster-whisper": {"host": os.getenv("FASTER_WHISPER_HOST", "cortex-faster-whisper"), "port": 8000, "path": "/health"},
    "cortex-api": {"host": os.getenv("CORTEX_API_HOST", "cortex-cortex-api"), "port": 8080, "path": "/health"},
}

def run_health_sweep():
    """Sweep all backend services and return health report."""
    report = {"timestamp": time.time(), "services": {}}
    for name, cfg in SERVICES.items():
        try:
            start = time.time()
            if cfg["path"]:
                url = f"http://{cfg['host']}:{cfg['port']}{cfg['path']}"
                r = requests.get(url, timeout=5)
                status = "healthy" if r.status_code == 200 else "unhealthy"
            else:
                s = socket.create_connection((cfg["host"], cfg["port"]), timeout=3)
                s.close()
                status = "healthy"
            elapsed = round((time.time() - start) * 1000, 1)
            report["services"][name] = {"status": status, "response_time_ms": elapsed}
        except Exception as e:
            report["services"][name] = {"status": "unhealthy", "error": str(e)}
    return json.dumps(report, indent=2)

if __name__ == "__main__":
    print(run_health_sweep())
