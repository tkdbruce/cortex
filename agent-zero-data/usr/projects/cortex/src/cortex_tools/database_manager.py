import psycopg2
import os
import json
from datetime import datetime

def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        user=os.getenv("POSTGRES_USER", "cortex_user"),
        password=os.getenv("POSTGRES_PASSWORD", "cortex_pass_2025"),
        database=os.getenv("POSTGRES_DB", "cortex_db"),
    )

def query_videos(status=None, limit=10):
    """Query videos from PostgreSQL."""
    conn = get_connection()
    cur = conn.cursor()
    if status:
        cur.execute("SELECT id, source_url, title, status, created_at FROM videos WHERE status = %s ORDER BY created_at DESC LIMIT %s", (status, limit))
    else:
        cur.execute("SELECT id, source_url, title, status, created_at FROM videos ORDER BY created_at DESC LIMIT %s", (limit,))
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def log_error(service_name, error_message, severity="error", context_data=None):
    """Log an error to the cortex_errors table."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO cortex_errors (service_name, error_message, severity, context_data) VALUES (%s, %s, %s, %s) RETURNING id",
        (service_name, error_message, severity, json.dumps(context_data or {}))
    )
    error_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"error_id": error_id, "logged_at": datetime.now().isoformat()})

def get_recent_errors(hours=24, limit=10):
    """Get recent errors from the cortex_errors table."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, service_name, error_message, severity, error_code, context_data, timestamp FROM cortex_errors WHERE timestamp > NOW() - INTERVAL '%s hours' ORDER BY timestamp DESC LIMIT %s",
        (hours, limit)
    )
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def update_video_status(video_id, status, error_message=None):
    """Update video processing status."""
    conn = get_connection()
    cur = conn.cursor()
    if error_message:
        cur.execute("UPDATE videos SET status = %s, error_message = %s, updated_at = NOW() WHERE id = %s", (status, error_message, video_id))
    else:
        cur.execute("UPDATE videos SET status = %s, updated_at = NOW() WHERE id = %s", (status, video_id))
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"video_id": video_id, "status": status})

def record_service_health(service_name, status, response_time_ms=None, details=None):
    """Record a service health check result."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO service_health (service_name, status, response_time_ms, details) VALUES (%s, %s, %s, %s)",
        (service_name, status, response_time_ms, json.dumps(details or {}))
    )
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"service": service_name, "status": status})

if __name__ == "__main__":
    print(get_recent_errors())
