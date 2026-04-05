import json
import os
from datetime import datetime

def log_error(service_name, error_message, severity="error", error_code=None, context_data=None):
    """Log an error to the cortex_errors table."""
    from cortex_tools.database_manager import log_error as db_log_error
    ctx = context_data or {}
    if error_code:
        ctx["error_code"] = error_code
    return db_log_error(service_name, error_message, severity, ctx)

def get_error_summary(hours=24):
    """Get a summarized error report for the last N hours."""
    from cortex_tools.database_manager import get_recent_errors
    errors = json.loads(get_recent_errors(hours=hours, limit=50))
    
    summary = {
        "period_hours": hours,
        "total_errors": len(errors),
        "by_severity": {},
        "by_service": {},
        "recent": []
    }
    
    for err in errors:
        sev = err.get("severity", "unknown")
        svc = err.get("service_name", "unknown")
        summary["by_severity"][sev] = summary["by_severity"].get(sev, 0) + 1
        summary["by_service"][svc] = summary["by_service"].get(svc, 0) + 1
        summary["recent"].append({
            "time": err.get("timestamp", ""),
            "service": svc,
            "message": err.get("error_message", "")[:100],
            "severity": sev
        })
    
    return json.dumps(summary, indent=2, default=str)

def mark_resolved(error_id):
    """Mark an error as resolved."""
    from cortex_tools.database_manager import get_connection
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE cortex_errors SET resolved = TRUE, resolved_at = NOW() WHERE id = %s", (error_id,))
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"error_id": error_id, "resolved": True})

if __name__ == "__main__":
    print(get_error_summary())
