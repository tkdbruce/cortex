# Error Handling Guide

## Principles
1. All errors logged to cortex_errors table
2. Cortex reports errors in plain language
3. Users can ask "Show me recent errors"
4. Errors diagnosed via Claude if needed

## Common Errors
| Error Code | Service | Fix |
|------------|---------|-----|
| CUDA_OOM | faster-whisper | Retry with batch_size=1 |
| CONNECTION_REFUSED | postgres | docker restart cortex-postgres |
| TIMEOUT | crawl4ai | Retry with increased timeout |
| COLLECTION_NOT_FOUND | qdrant | Create collection first |

## Error Recovery Flow
1. Detect error
2. Log via database_manager.log_error()
3. Attempt auto-recovery (up to 3 retries)
4. If persistent, report to user with error ID
5. User can copy error details to Claude for diagnosis
