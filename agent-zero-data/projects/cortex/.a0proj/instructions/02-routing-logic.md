# Routing Logic
- **Health Check**: Run `health_checker.py` on initialization.
- **Media Input**: If URL -> `video_orchestrator.py`.
- **Query**: If question -> `vector_store.py` -> `fact_checker.py`.
- **Errors**: Always log to `error_logger.py` before reporting to user.
