
import socket
import json

def run_health_sweep():
    services = {
        "PostgreSQL (DB)": 5432,
        "Redis (Queue)": 6379,
        "Qdrant (Vector)": 6333,
        "Whisper (Transcribe)": 8000,
        "API (Gateway)": 8080,
        "Crawl4AI (Web)": 11235
    }

    # Check both localhost and the default Docker Gateway
    targets = ["localhost", "172.17.0.1", "host.docker.internal"]
    results = {}

    for name, port in services.items():
        status = "unreachable"
        via = ""
        for target in targets:
            try:
                s = socket.create_connection((target, port), timeout=1)
                s.close()
                status = "healthy"
                via = f"on {target}"
                break
            except Exception:
                continue
        results[name] = {"status": status, "via": via}

    # Summary
    healthy_count = sum(1 for r in results.values() if r["status"] == "healthy")
    total = len(services)
    results["_summary"] = f"{healthy_count}/{total} services operational"
    return json.dumps(results, indent=2)

if __name__ == "__main__":
    print(run_health_sweep())
