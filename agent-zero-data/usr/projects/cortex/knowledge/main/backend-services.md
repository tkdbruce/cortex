# Backend Services Registry

## Service Overview
All services run on the `cortex_net` Docker network and are accessible from Agent Zero via `localhost` (host port mapping).

| Service | Host Port | Container Port | Purpose |
|---------|-----------|----------------|---------|
| PostgreSQL | 5432 | 5432 | Central data store |
| Redis | 6379 | 6379 | Task queue + caching |
| Qdrant | 6333 | 6333 | Vector database |
| Crawl4AI | 11235 | 11235 | Web scraping |
| Faster-Whisper | 8000 | 8000 | Speech-to-text |
| Cortex API | 8080 | 8080 | Health gateway |

## Health Check Endpoints
- PostgreSQL: TCP check on port 5432
- Redis: `redis-cli ping` → PONG
- Qdrant: `GET /` → JSON with version info
- Crawl4AI: `GET /health` → `{"status":"ok"}`
- Faster-Whisper: `GET /health` → `{"status":"healthy"}`
- Cortex API: `GET /health` → `{"status":"healthy","services":{...}}`

## Restart Commands
```bash
docker restart cortex-postgres
docker restart cortex-redis
docker restart cortex-qdrant
docker restart cortex-crawl4ai
docker restart cortex-faster-whisper
docker restart cortex-cortex-api
docker restart cortex-celery-worker
```
