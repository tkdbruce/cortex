# Backend Integration Guide

## Service Endpoints
All services run on the host machine and are accessible from Agent Zero via `localhost`:

| Service | URL | Purpose |
|---------|-----|---------|
| PostgreSQL | localhost:5432 | Metadata, transcriptions, claims, guides, errors |
| Redis | localhost:6379 | Task queue, caching |
| Qdrant | localhost:6333 | Vector search for transcriptions |
| Crawl4AI | localhost:11235 | Web scraping |
| Faster-Whisper | localhost:8000 | Speech-to-text transcription |
| Cortex API | localhost:8080 | Health aggregation, API routing |

## Using Python Tools
All tools are in `/a0/usr/projects/cortex/src/cortex_tools/`. Run them via code_execution_tool:

```python
# Health check
exec(open('/a0/usr/projects/cortex/src/cortex_tools/health_checker.py').read())
print(run_health_sweep())

# Database query
exec(open('/a0/usr/projects/cortex/src/cortex_tools/database_manager.py').read())
print(query_videos(status="transcribed"))

# Error logging
exec(open('/a0/usr/projects/cortex/src/cortex_tools/database_manager.py').read())
print(log_error("faster-whisper", "GPU OOM", "critical", {"video_id": "abc123"}))

# Vector search
exec(open('/a0/usr/projects/cortex/src/cortex_tools/vector_store.py').read())
print(search("climate change claims"))
```

## Celery Task Queue
Submit background tasks via Redis broker at `redis://localhost:6379/0`.
