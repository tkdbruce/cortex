# Tool Registry

## Available Python Tools
All tools are in `/a0/usr/projects/cortex/src/cortex_tools/`.

### Loading a Tool
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/<tool>.py').read())
```

### Tool Summary

| Tool | Key Functions | Purpose |
|------|--------------|---------|
| `health_checker` | `run_health_sweep()` | Check all 6 backend services |
| `database_manager` | `query_videos()`, `log_error()`, `get_recent_errors()`, `update_video_status()`, `record_service_health()` | PostgreSQL operations |
| `error_logger` | `log_error()`, `get_error_summary()`, `mark_resolved()` | Centralized error tracking |
| `utils` | `call_openrouter()`, `clean_transcript()`, `chunk_text()` | LLM calls + text processing |
| `video_orchestrator` | `download_video()`, `submit_transcription()`, `process_youtube_url()` | Download + transcribe videos |
| `transcription_manager` | `save_transcription()`, `save_chunks()`, `get_transcription_status()`, `get_transcription()`, `get_chunks()`, `list_transcriptions()` | Transcription lifecycle with DB persistence |
| `fact_checker` | `extract_claims()`, `verify_claim()`, `fact_check_batch()` | Claim extraction + verification |
| `vector_store` | `search()`, `upsert_points()`, `create_collection()`, `list_collections()`, `delete_collection()`, `get_collection_info()`, `delete_points()` | Qdrant vector operations with actual semantic search + embeddings |
| `crawl4ai_manager` | `crawl()`, `crawl_stream()`, `get_markdown()`, `screenshot()`, `get_pdf()`, `execute_js()`, `llm_query()`, `submit_crawl_job()`, `get_job_status()`, `health_check()` | Web scraping & content extraction via Crawl4AI API |
| `guide_synthesizer` | `synthesize_guide()`, `save_guide()`, `get_guide()`, `list_guides()`, `generate_branch_options()`, `save_branch_suggestion()` | LLM-powered guide generation from transcripts + claims |
| `pipeline_orchestrator` | `run_full_pipeline()`, `get_pipeline_status()`, `retry_failed_step()`, `cancel_pipeline()`, `list_pipelines()` | Full 10-step video-to-guide pipeline with error handling |
| `claim_manager` | `save_claim()`, `save_claims_batch()`, `get_claims()`, `update_fact_check_status()`, `get_pending_fact_checks()`, `get_claim_stats()`, `get_claim_sources()`, `delete_claim()` | Claims table CRUD + fact-check persistence |
| `video_manager` | `create_video()`, `get_video()`, `get_video_with_transcript()`, `get_video_with_guides()`, `list_videos()`, `update_video()`, `delete_video()`, `get_video_stats()` | Videos table full CRUD |
| `celery_manager` | `get_queue_stats()`, `submit_task()`, `get_task_status()`, `list_active_tasks()`, `revoke_task()`, `flush_results()`, `health_check()` | Celery worker management via Redis |
| `report_generator` | `generate_error_report()`, `generate_video_report()`, `generate_health_report()`, `generate_progress_report()`, `export_for_claude()` | User-friendly error, progress, and health reports |
| `redis_manager` | `cache_set()`, `cache_get()`, `session_set()`, `session_get()`, `queue_push()`, `queue_pop()`, `rate_limit_check()`, `get_memory_info()` | Redis caching, sessions, queues, and rate limiting |
| `cortex_api_client` | `get_health()`, `submit_task()`, `get_task_status()`, `search_transcripts()`, `get_video()`, `list_videos()`, `get_errors()` | Cortex FastAPI gateway client |
