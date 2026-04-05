"""Celery Manager - Background task management via Celery + Redis."""
import json
import os
import redis

REDIS_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

def _get_redis_client(db=0):
    return redis.from_url(f"redis://{os.getenv('POSTGRES_HOST', 'localhost').replace('postgres', 'redis') if 'postgres' in os.getenv('POSTGRES_HOST', '') else os.getenv('REDIS_HOST', 'localhost')}:{os.getenv('REDIS_PORT', '6379')}/{db}")

def _get_redis():
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", "6379"))
    return redis.Redis(host=host, port=port, db=0, decode_responses=True)

def _get_result_redis():
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", "6379"))
    return redis.Redis(host=host, port=port, db=1, decode_responses=True)

def get_queue_stats():
    """Get Celery queue depth and worker status."""
    r = _get_redis()
    stats = {
        "broker": f"redis://{os.getenv('REDIS_HOST', 'localhost')}:{os.getenv('REDIS_PORT', '6379')}",
        "queues": {},
        "workers": [],
    }
    
    # Get queue lengths
    for key in r.scan_iter("celery*"):
        if r.type(key) == "list":
            stats["queues"][key] = r.llen(key)
    
    # Get active keys count
    stats["total_keys"] = r.dbsize()
    
    return json.dumps(stats, indent=2, default=str)

def submit_task(task_name, args=None, kwargs=None, queue="celery"):
    """
    Submit a task to the Celery queue.
    
    Args:
        task_name: Fully qualified task name (e.g., 'tasks.transcribe_video')
        args: Positional arguments list
        kwargs: Keyword arguments dict
        queue: Target queue name
    
    Returns:
        dict with task_id
    """
    import uuid
    task_id = str(uuid.uuid4())
    body = {
        "id": task_id,
        "task": task_name,
        "args": args or [],
        "kwargs": kwargs or {},
        "retries": 0,
        "timelimit": [None, None],
        "expires": None,
    }
    r = _get_redis()
    r.rpush(queue, json.dumps(body))
    return json.dumps({"task_id": task_id, "task": task_name, "queue": queue, "status": "queued"})

def get_task_status(task_id):
    """
    Check the status of a Celery task via result backend.
    
    Args:
        task_id: Task UUID
    
    Returns:
        dict with status (PENDING/STARTED/SUCCESS/FAILURE/RETRY) and result
    """
    r = _get_result_redis()
    key = f"celery-task-meta-{task_id}"
    data = r.get(key)
    if not data:
        # Check if it's still in the queue
        for qkey in r.scan_iter("celery*"):
            if r.type(qkey) == "list":
                for item in r.lrange(qkey, 0, -1):
                    try:
                        task = json.loads(item)
                        if task.get("id") == task_id:
                            return json.dumps({"task_id": task_id, "status": "queued", "queue": qkey})
                    except json.JSONDecodeError:
                        pass
        return json.dumps({"task_id": task_id, "status": "not_found"})
    
    result = json.loads(data)
    return json.dumps({
        "task_id": task_id,
        "status": result.get("status", "unknown"),
        "result": result.get("result"),
        "traceback": result.get("traceback"),
        "date_done": result.get("date_done"),
    }, indent=2, default=str)

def list_active_tasks():
    """List all tasks currently in queues."""
    r = _get_redis()
    tasks = []
    for qkey in r.scan_iter("celery*"):
        if r.type(qkey) == "list":
            length = r.llen(qkey)
            for item in r.lrange(qkey, 0, -1):
                try:
                    task = json.loads(item)
                    tasks.append({
                        "queue": qkey,
                        "task_id": task.get("id"),
                        "task_name": task.get("task"),
                        "retries": task.get("retries", 0),
                    })
                except json.JSONDecodeError:
                    pass
    return json.dumps({"active_tasks": len(tasks), "tasks": tasks}, indent=2, default=str)

def revoke_task(task_id):
    """Mark a task as revoked (cancelled)."""
    r = _get_redis()
    revoked_key = "_revoked"
    r.sadd(revoked_key, task_id)
    
    # Also try to remove from queues
    removed = 0
    for qkey in r.scan_iter("celery*"):
        if r.type(qkey) == "list":
            items = r.lrange(qkey, 0, -1)
            new_items = [item for item in items if json.loads(item).get("id") != task_id]
            if len(new_items) < len(items):
                r.delete(qkey)
                for item in new_items:
                    r.rpush(qkey, item)
                removed += 1
    
    return json.dumps({"task_id": task_id, "revoked": True, "removed_from_queues": removed})

def flush_results():
    """Clear all task results from the result backend."""
    r = _get_result_redis()
    count = 0
    for key in r.scan_iter("celery-task-meta-*"):
        r.delete(key)
        count += 1
    return json.dumps({"flushed": count})

def health_check():
    """Check if Redis broker is accessible."""
    try:
        r = _get_redis()
        return r.ping()
    except Exception as e:
        return json.dumps({"status": "unhealthy", "error": str(e)})

if __name__ == "__main__":
    print("Celery Manager loaded")
    print(f"Broker: {REDIS_URL}")
    print(f"Health: {health_check()}")
