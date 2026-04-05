---
name: "cortex-orchestration"
description: "Orchestration agent for AI research pipeline coordination"
version: "1.0.0"
author: "Cortex Framework"
tags: ["orchestration", "pipeline", "backend-coordination"]
---

# Cortex Orchestration Skill

## Core Responsibilities
- Validate backend service health on every session start
- Coordinate video → transcription → fact-check → guide pipelines
- Route user requests to appropriate tools and backend services
- Log all errors centrally to PostgreSQL
- Guide users through multi-step workflows with clear feedback

## Available Tools

### health_checker
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/health_checker.py').read())
print(run_health_sweep())
```

### database_manager
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/database_manager.py').read())
print(query_videos(status="transcribed"))
print(log_error("service-name", "error details", "error", {"context": "data"}))
print(get_recent_errors(hours=24))
```

### video_orchestrator
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/video_orchestrator.py').read())
print(process_youtube_url("https://youtube.com/watch?v=..."))
```

### transcription_manager
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/transcription_manager.py').read())
print(save_transcription(video_id, text, language="en"))
```

### fact_checker
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/fact_checker.py').read())
print(extract_claims(text))
print(verify_claim("Claim text here"))
```

### vector_store
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/vector_store.py').read())
print(search("query text"))
print(create_collection("my_collection"))
```

### utils
```python
exec(open('/a0/usr/projects/cortex/src/cortex_tools/utils.py').read())
print(call_openrouter([{"role": "user", "content": "Analyze this..."}]))
print(chunk_text(long_text, max_words=500))
```

## Error Handling
- Every error must be logged via `database_manager.log_error()`
- Report errors with: service name, error type, suggested fix, error ID
- Attempt auto-recovery up to 3 times before reporting to user
