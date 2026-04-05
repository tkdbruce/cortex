"""Redis Manager - Direct Redis operations for caching, sessions, and rate limiting."""
import json
import os
import redis
import time

def _get_redis(db=0):
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", "6379"))
    return redis.Redis(host=host, port=port, db=db, decode_responses=True)

def cache_set(key, value, ttl=3600):
    """
    Set a cached value with TTL.
    
    Args:
        key: Cache key
        value: Value to cache (auto-serialized if not string)
        ttl: Time-to-live in seconds (default 1 hour)
    
    Returns:
        True if set successfully
    """
    r = _get_redis()
    if not isinstance(value, str):
        value = json.dumps(value, default=str)
    return r.setex(key, ttl, value)

def cache_get(key):
    """
    Get a cached value.
    
    Returns:
        Cached value (auto-deserialized if JSON) or None
    """
    r = _get_redis()
    value = r.get(key)
    if value is None:
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return value

def cache_delete(key):
    """Delete a cached value."""
    r = _get_redis()
    return r.delete(key)

def cache_delete_pattern(pattern):
    """Delete all keys matching a pattern."""
    r = _get_redis()
    count = 0
    for key in r.scan_iter(match=pattern):
        r.delete(key)
        count += 1
    return count

def cache_has(key):
    """Check if a key exists in cache."""
    r = _get_redis()
    return r.exists(key) > 0

def cache_ttl(key):
    """Get remaining TTL for a key in seconds."""
    r = _get_redis()
    return r.ttl(key)

def session_set(session_id, data, ttl=86400):
    """
    Store session data.
    
    Args:
        session_id: Session identifier
        data: Session data dict
        ttl: Session TTL in seconds (default 24 hours)
    """
    key = f"session:{session_id}"
    return cache_set(key, data, ttl)

def session_get(session_id):
    """Retrieve session data."""
    return cache_get(f"session:{session_id}")

def session_delete(session_id):
    """Delete a session."""
    return cache_delete(f"session:{session_id}")

def session_refresh(session_id, ttl=86400):
    """Refresh session TTL (extend expiry)."""
    r = _get_redis()
    key = f"session:{session_id}"
    if r.exists(key):
        return r.expire(key, ttl)
    return False

def queue_length(queue_name="default"):
    """Get the length of a Redis list (queue)."""
    r = _get_redis()
    return r.llen(f"queue:{queue_name}")

def queue_push(queue_name, item, side="right"):
    """
    Push an item onto a queue.
    
    Args:
        queue_name: Queue name
        item: Item to push (auto-serialized)
        side: "left" or "right"
    """
    r = _get_redis()
    key = f"queue:{queue_name}"
    if not isinstance(item, str):
        item = json.dumps(item, default=str)
    if side == "left":
        return r.lpush(key, item)
    return r.rpush(key, item)

def queue_pop(queue_name, side="left"):
    """Pop an item from a queue."""
    r = _get_redis()
    key = f"queue:{queue_name}"
    item = r.lpop(key) if side == "left" else r.rpop(key)
    if item is None:
        return None
    try:
        return json.loads(item)
    except (json.JSONDecodeError, TypeError):
        return item

def queue_peek(queue_name, count=5):
    """Peek at items in a queue without removing them."""
    r = _get_redis()
    key = f"queue:{queue_name}"
    items = r.lrange(key, 0, count - 1)
    result = []
    for item in items:
        try:
            result.append(json.loads(item))
        except (json.JSONDecodeError, TypeError):
            result.append(item)
    return result

def rate_limit_check(key, limit=100, window=60):
    """
    Check if a rate limit is exceeded using a sliding window counter.
    
    Args:
        key: Rate limit key (e.g., "user:123:api")
        limit: Max requests per window
        window: Window size in seconds
    
    Returns:
        dict with allowed, remaining, reset_at
    """
    r = _get_redis()
    pipe = r.pipeline()
    now = time.time()
    window_key = f"ratelimit:{key}:{int(now // window)}"
    
    pipe.incr(window_key)
    pipe.expire(window_key, window * 2)
    results = pipe.execute()
    
    count = results[0]
    allowed = count <= limit
    remaining = max(0, limit - count)
    reset_at = int((int(now // window) + 1) * window)
    
    return {
        "allowed": allowed,
        "current": count,
        "limit": limit,
        "remaining": remaining,
        "reset_at": reset_at,
    }

def get_memory_info():
    """Get Redis memory usage info."""
    r = _get_redis()
    info = r.info("memory")
    return json.dumps({
        "used_memory_human": info.get("used_memory_human"),
        "used_memory_peak_human": info.get("used_memory_peak_human"),
        "used_memory_rss_human": info.get("used_memory_rss_human"),
        "maxmemory_human": info.get("maxmemory_human"),
        "used_memory_pct": round(info.get("used_memory", 0) / max(info.get("maxmemory", 1), 1) * 100, 1) if info.get("maxmemory") else "unlimited",
    }, indent=2)

def get_server_info():
    """Get Redis server info."""
    r = _get_redis()
    info = r.info("server")
    return json.dumps({
        "redis_version": info.get("redis_version"),
        "uptime_in_days": info.get("uptime_in_days"),
        "connected_clients": info.get("connected_clients"),
        "total_connections_received": info.get("total_connections_received"),
    }, indent=2)

def flush_db(db=0):
    """Flush all keys from a specific database."""
    r = _get_redis(db=db)
    return r.flushdb()

def health_check():
    """Check if Redis is accessible."""
    try:
        r = _get_redis()
        return r.ping()
    except Exception as e:
        return json.dumps({"status": "unhealthy", "error": str(e)})

if __name__ == "__main__":
    print("Redis Manager loaded")
    print(f"Health: {health_check()}")
