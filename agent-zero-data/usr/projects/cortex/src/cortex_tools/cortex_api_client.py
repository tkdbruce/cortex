"""Cortex API Client - Talk to the Cortex FastAPI gateway on port 8080."""
import json
import os
import requests

def _get_base_url():
    host = os.getenv("CORTEX_API_HOST", "cortex-cortex-api")
    port = os.getenv("CORTEX_API_PORT", "8080")
    return f"http://{host}:{port}"

def _get(path, timeout=10):
    url = f"{_get_base_url()}{path}"
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.json()

def _post(path, payload, timeout=30):
    url = f"{_get_base_url()}{path}"
    r = requests.post(url, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()

def get_health():
    """Get aggregated health from the Cortex API gateway."""
    return _get("/health")

def get_service_status(service_name):
    """Get individual service status from the API."""
    return _get(f"/health/{service_name}")

def get_api_metrics():
    """Get API-level metrics."""
    try:
        return _get("/metrics")
    except requests.exceptions.HTTPError:
        return _get("/stats")

def submit_task(task_type, payload):
    """
    Route a task through the Cortex API.
    
    Args:
        task_type: Task type (e.g., "transcribe", "fact_check", "guide")
        payload: Task payload dict
    
    Returns:
        API response with task ID
    """
    return _post(f"/tasks/{task_type}", payload)

def get_task_status(task_id):
    """Check task status via the API."""
    return _get(f"/tasks/{task_id}")

def list_tasks(status=None):
    """List tasks via the API."""
    path = "/tasks"
    if status:
        path += f"?status={status}"
    return _get(path)

def search_transcripts(query, video_id=None, limit=10):
    """Search transcriptions via the API."""
    payload = {"query": query, "limit": limit}
    if video_id:
        payload["video_id"] = video_id
    return _post("/search/transcripts", payload)

def get_video(video_id):
    """Get video details via the API."""
    return _get(f"/videos/{video_id}")

def list_videos(status=None, limit=20):
    """List videos via the API."""
    path = f"/videos?limit={limit}"
    if status:
        path += f"&status={status}"
    return _get(path)

def get_errors(hours=24, severity=None):
    """Get errors via the API."""
    path = f"/errors?hours={hours}"
    if severity:
        path += f"&severity={severity}"
    return _get(path)

def health_check():
    """Check if the Cortex API is accessible."""
    try:
        return get_health()
    except Exception as e:
        return json.dumps({"status": "unhealthy", "error": str(e)})

if __name__ == "__main__":
    print("Cortex API Client loaded")
    print(f"Target: {_get_base_url()}")
    print(f"Health: {health_check()}")
