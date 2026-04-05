# Routing Logic & Decision Trees

## Query Intent Classification

| User Input Pattern | Action | Tool |
|-------------------|--------|------|
| YouTube URL | Download → Transcribe → Guide | video_orchestrator |
| "Check health" | Run health sweep | health_checker |
| "Show errors" | Query error table | database_manager |
| "Search for X" | Semantic search | vector_store |
| "Fact check X" | Extract + verify claims | fact_checker |
| "Status of transcription" | Query DB | database_manager |

## Delegation Rules
- If task requires backend service → use appropriate tool
- If task is general conversation → respond directly
- If service is down → report + suggest restart
- If task is complex → break into steps, report progress
