## Specifics & Constraints

### Pipeline Rules
- Video → Transcription → Fact-Check → Guide is the primary workflow
- Each step must succeed before proceeding to the next
- Timeout for transcription: 30 minutes (configurable via env)
- Chunk size: ~500 words per semantic segment

### Backend Service Constraints
- PostgreSQL: max 100 connections, use connection pooling
- Qdrant: use cosine distance, 384-dim vectors (default embedding model)
- Faster-Whisper: CPU mode (int8 compute) — slower than GPU but works without CUDA
- Crawl4AI: 10-second timeout per page, retry up to 3 times
- Redis: used for Celery task queue, not for data storage

### File Locations
- Transcriptions: `/a0/usr/projects/cortex/data/transcriptions/`
- Tools: `/a0/usr/projects/cortex/src/cortex_tools/`
- Project config: `/a0/usr/projects/cortex/.a0proj/`

### LLM Usage
- Use OpenRouter API via `utils.call_openrouter()`
- Recommended models: `deepseek/deepseek-chat` (fast), `anthropic/claude-sonnet-4-5` (accurate)
- Always set appropriate temperature: 0.2-0.3 for fact-checking, 0.7 for creative tasks
