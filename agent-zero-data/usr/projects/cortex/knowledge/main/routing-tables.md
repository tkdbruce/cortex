# Routing Tables

## Intent Classification

| User Input Pattern | Intent | Tool/Action |
|-------------------|--------|-------------|
| YouTube URL (`youtube.com`, `youtu.be`) | Video analysis | `video_orchestrator.process_youtube_url()` |
| "check health" / "status" / "are services up" | Health check | `health_checker.run_health_sweep()` |
| "show errors" / "what broke" / "recent errors" | Error report | `error_logger.get_error_summary()` |
| "search for X" / "find X in transcripts" | Semantic search | `vector_store.search()` |
| "fact check X" / "verify X" | Fact checking | `fact_checker.verify_claim()` |
| "transcription status" / "is my video done" | Status query | `database_manager.query_videos()` |
| "list videos" / "show my videos" | Video listing | `database_manager.query_videos()` |
| "create collection" / "setup vector store" | Vector setup | `vector_store.create_collection()` |
| "analyze this text" / "summarize" | LLM analysis | `utils.call_openrouter()` |

## Error Routing

| Error Pattern | Likely Service | Recovery Action |
|--------------|---------------|-----------------|
| Connection refused :5432 | PostgreSQL | `docker restart cortex-postgres` |
| Connection refused :6379 | Redis | `docker restart cortex-redis` |
| Connection refused :6333 | Qdrant | `docker restart cortex-qdrant` |
| Connection refused :8000 | Faster-Whisper | `docker restart cortex-faster-whisper` |
| Connection refused :11235 | Crawl4AI | `docker restart cortex-crawl4ai` |
| Connection refused :8080 | Cortex API | `docker restart cortex-cortex-api` |
| CUDA OOM / GPU memory | Faster-Whisper | Already on CPU mode — check disk space |
| Timeout on transcription | Faster-Whisper | Retry with smaller audio or increase timeout |
| Collection not found | Qdrant | `vector_store.create_collection()` first |
