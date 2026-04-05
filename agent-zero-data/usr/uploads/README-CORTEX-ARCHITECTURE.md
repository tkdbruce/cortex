# CORTEX: Full-Stack AI Research & Automation Orchestrator
## Complete Architecture & Implementation Guide

**Last Updated**: April 5, 2026  
**Version**: 1.0.0 Production Scaffold  
**Status**: Ready for one-shot Docker build

---

## 🎯 Mission Statement

**Cortex** is the orchestration agent that lives inside Agent Zero 1.7. When a user selects Cortex from the agent dropdown and sends their first message, Cortex:

1. **Validates** all backend services (health check sweep)
2. **Routes** user queries to appropriate tools and agents
3. **Orchestrates** multi-step pipelines (video download → transcribe → fact-check → synthesize guide)
4. **Manages** centralized error logging and reporting
5. **Learns** from patterns in PostgreSQL vector store (Qdrant)

Cortex is **not** a new service—it's a specialized agent profile within Agent Zero that coordinates the entire backend infrastructure via Python tools and API endpoints.

---

## 📋 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    AGENT ZERO 1.7 (Kali Linux)                 │
│                    Docker Container on Host                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────────────┐  ┌──────────────────────┐             │
│  │  Agent Zero Chat     │  │  Cortex Agent        │             │
│  │  (Frontend UI)       │  │  (Orchestrator)      │             │
│  │  - Select from       │  │  - Health checks     │             │
│  │    dropdown          │  │  - Tool routing      │             │
│  │  - User messages     │  │  - Error logging     │             │
│  └──────────────────────┘  └──────────────────────┘             │
│         │                           │                            │
│         └───────────────┬───────────┘                            │
│                         │                                        │
│         ┌───────────────────────────────┐                        │
│         │  Python Tools Library         │                        │
│         │  (Run via code_execution_tool)│                        │
│         └───────────────────────────────┘                        │
│                         │                                        │
└─────────────────────────┼────────────────────────────────────────┘
                          │
                    [Shared Volumes]
                    /transcriptions/
                    /cortex-projects/
                          │
        ┌─────────────────────────────────────────┐
        │  BACKEND DOCKER COMPOSE STACK           │
        │  (All services on cortex_net)           │
        ├─────────────────────────────────────────┤
        │                                          │
        │  • Faster-Whisper (GPU transcription)   │
        │  • Crawl4AI + yt-dlp (web scraping)     │
        │  • PostgreSQL 15 (metadata + vectors)   │
        │  • Qdrant (semantic search)             │
        │  • Redis (task queue)                   │
        │  • Celery workers (async tasks)         │
        │  • FastAPI health check gateway         │
        │                                          │
        └─────────────────────────────────────────┘
```

---

## 🗂️ Directory Structure (Complete)

```
/a0/usr/projects/cortex/
├── .a0proj/                          # Agent Zero project metadata
│   ├── project.json                  # Project config (name, description)
│   ├── variables.env                 # Non-sensitive vars (backend URLs, ports)
│   ├── secrets.env                   # Sensitive vars (DB passwords, API keys)
│   └── instructions/
│       ├── 01-cortex-mission.md      # Core mission + role
│       ├── 02-routing-logic.md       # Decision trees + routing rules
│       ├── 03-backend-integration.md # How to call backend endpoints
│       └── 04-error-handling.md      # Error recovery patterns
│
├── knowledge/                        # Vector-indexed knowledge for Cortex
│   ├── main/
│   │   ├── backend-services.md       # Details of each Docker service
│   │   ├── routing-tables.md         # Query intent → tool mapping
│   │   ├── tool-registry.md          # All available tools + signatures
│   │   └── transcription-schema.md   # Metadata fields, cleanup rules
│   └── fragments/
│       └── (auto-populated by Cortex)
│
├── src/                              # Source files
│   ├── docker-compose.yml            # Complete backend stack
│   ├── Dockerfile                    # Optional: custom Cortex image
│   ├── cortex-tools.yaml             # Tool definitions + metadata
│   ├── cortex_tools/                 # Python tools library
│   │   ├── __init__.py
│   │   ├── health_checker.py         # Health check sweep
│   │   ├── video_orchestrator.py     # Video → transcript → guide pipeline
│   │   ├── transcription_manager.py  # Transcription lifecycle
│   │   ├── fact_checker.py           # Fact-checking orchestration
│   │   ├── vector_store.py           # Qdrant queries
│   │   ├── database_manager.py       # PostgreSQL queries + error logging
│   │   ├── error_logger.py           # Centralized error handler
│   │   └── utils.py                  # Shared utilities
│   └── prompts/                      # Cortex-specific system prompts
│       ├── agent.system.md           # Main Cortex system prompt
│       ├── tools.md                  # Tool usage guidelines
│       └── error-recovery.md         # Error handling instructions
│
├── data/
│   ├── transcriptions/               # Centralized transcription storage
│   │   ├── youtube/
│   │   │   └── {video_id}/
│   │   │       ├── raw_transcript.txt
│   │   │       ├── cleaned_transcript.txt
│   │   │       ├── part_1_of_3.txt (if > 500 words)
│   │   │       └── metadata.json
│   │   ├── reddit/
│   │   ├── podcasts/
│   │   └── other_sources/
│   └── database/                     # PostgreSQL data (mounted volume)
│
└── docs/
    ├── DEPLOYMENT.md                 # How to deploy + troubleshoot
    ├── API-ENDPOINTS.md              # Backend API reference
    └── TOOL-REFERENCE.md             # Each tool's signature + examples
```

---

## 🚀 PostgreSQL Schema

**Core Tables for Cortex Operation:**

```sql
-- Video/media metadata
CREATE TABLE videos (
    id SERIAL PRIMARY KEY,
    source_type VARCHAR(50),  -- 'youtube', 'reddit', 'podcast', etc.
    source_url TEXT UNIQUE,
    title TEXT,
    channel_or_author VARCHAR(255),
    duration_seconds INT,
    language_detected VARCHAR(10),
    downloaded_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(50),  -- 'downloading', 'queued_for_transcription', 'transcribing', 'transcribed', 'cleaned_up'
    file_path TEXT,
    metadata JSONB
);

-- Transcriptions
CREATE TABLE transcriptions (
    id SERIAL PRIMARY KEY,
    video_id INT REFERENCES videos(id),
    content TEXT,
    content_word_count INT,
    language VARCHAR(10),
    translated BOOLEAN DEFAULT FALSE,
    original_language VARCHAR(10),
    transcription_model VARCHAR(100),  -- e.g., 'faster-whisper-large-v3'
    chunks_count INT,
    created_at TIMESTAMP DEFAULT NOW(),
    cleaned_at TIMESTAMP
);

-- Transcript chunks (for large videos split into ~500-word segments)
CREATE TABLE transcript_chunks (
    id SERIAL PRIMARY KEY,
    transcription_id INT REFERENCES transcriptions(id),
    chunk_number INT,
    part_label VARCHAR(255),  -- e.g., "Part 1 of 3: Introduction to X"
    content TEXT,
    word_count INT,
    vector_stored BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Claims extracted from transcripts
CREATE TABLE claims (
    id SERIAL PRIMARY KEY,
    transcript_chunk_id INT REFERENCES transcript_chunks(id),
    claim_text TEXT,
    confidence_score FLOAT,
    fact_check_status VARCHAR(50),  -- 'pending', 'verified', 'disputed', 'unverifiable'
    credibility_score FLOAT,
    fact_check_sources JSONB,  -- Array of {source, url, result}
    created_at TIMESTAMP DEFAULT NOW()
);

-- Synthesized guides
CREATE TABLE guides (
    id SERIAL PRIMARY KEY,
    primary_video_id INT REFERENCES videos(id),
    title TEXT,
    content TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

-- Branch suggestions (user choice menu)
CREATE TABLE branch_suggestions (
    id SERIAL PRIMARY KEY,
    guide_id INT REFERENCES guides(id),
    option_number INT,
    title VARCHAR(255),
    description TEXT,
    reasoning TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Centralized error logging
CREATE TABLE cortex_errors (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT NOW(),
    service_name VARCHAR(100),  -- e.g., 'faster-whisper', 'crawl4ai', 'postgres'
    error_code VARCHAR(50),
    error_message TEXT,
    stack_trace TEXT,
    severity VARCHAR(20),  -- 'info', 'warning', 'error', 'critical'
    context_data JSONB,  -- Additional context (user_id, task_id, etc.)
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP
);

-- Service health history (for diagnostics)
CREATE TABLE service_health (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(100),
    port INT,
    status VARCHAR(50),  -- 'healthy', 'unhealthy', 'timeout'
    response_time_ms INT,
    checked_at TIMESTAMP DEFAULT NOW()
);
```

---

## 🛠️ Docker Compose Stack

**Key Decisions:**

- **Network**: Single `cortex_net` bridge for all services
- **Volumes**: Shared `/transcriptions/` mounted to both Agent Zero + backend
- **Memory Limits**: Agent Zero gets 16GB, Faster-Whisper gets 8GB (GPU), others flexible
- **Health Checks**: Every service has a health check; FastAPI gateway aggregates them
- **Retry Logic**: Docker restart policies + application-level retry in tools
- **Port Allocation**: Static ports defined in `variables.env`; if conflict, script auto-increments

See `docker-compose.yml` in this scaffold.

---

## 🧠 Cortex Agent Profile (Inside Agent Zero)

**Location**: `/a0/agents/cortex/`

**Structure**:
```
/a0/agents/cortex/
├── prompts/
│   ├── agent.system.md           # Main system prompt (role, responsibilities)
│   ├── agent.system.main.role.md # Cortex's role as orchestrator
│   └── agent.system.main.communication.md # How to communicate with user
└── skills/
    └── cortex-orchestration.md   # SKILL.md file defining Cortex's expertise
```

**System Prompt Highlights** (see `.a0proj/instructions/` for full version):
- "You are Cortex, the orchestration agent. Your job is to coordinate all backend infrastructure."
- "You have access to these tools: health_checker, video_orchestrator, fact_checker, vector_store_query, error_reporter"
- "When a user first talks to you, run a health check to validate all services."
- "For every request, decide which tools to call and in what order."
- "Log all errors to the centralized error table; never suppress them."

---

## 🔧 Python Tools Library

**Location**: `/a0/usr/projects/cortex/src/cortex_tools/`

Each tool is a Python class that Cortex can call via the `code_execution_tool`. Tools are designed to:
- Return structured JSON responses
- Log errors to PostgreSQL
- Have retry logic built in
- Connect to backend APIs or databases directly

### Core Tools:

#### 1. **health_checker.py**
- Sweeps all Docker services on startup
- Returns: `{service_name: {status, response_time_ms, error_if_any}}`
- Called: Automatically when Cortex initializes

#### 2. **video_orchestrator.py**
- Orchestrates full pipeline: download → transcribe → chunk → fact-check → synthesize
- Returns: `{guide_id, chunks, claims, branches}`

#### 3. **transcription_manager.py**
- Handles video file lifecycle (download, wait for transcription, cleanup)
- Calls Faster-Whisper via Celery
- Returns: `{transcription_id, chunks_count, word_count}`

#### 4. **fact_checker.py**
- Extracts claims, fact-checks against authority sources
- Uses OpenRouter LLM for analysis
- Returns: `{claims: [{text, credibility_score, sources}]}`

#### 5. **vector_store.py**
- Queries Qdrant for semantic similarity ("Find all claims about X topic")
- Returns: `{results: [{chunk_id, similarity_score, content}]}`

#### 6. **database_manager.py**
- Direct PostgreSQL queries (metadata, logging, reporting)
- Returns: Query results as JSON

#### 7. **error_logger.py**
- Logs errors to `cortex_errors` table
- Called by other tools when exceptions occur
- Returns: `{error_id, logged_at}`

#### 8. **utils.py**
- Shared utilities (LLM calls, cleaning transcripts, semantic chunking)
- Used by multiple tools

---

## 🔄 User Workflow (Example: YouTube Video → Comprehensive Guide)

1. **User selects Cortex, pastes YouTube URL**
   ```
   Cortex, analyze this video: https://www.youtube.com/watch?v=...
   ```

2. **Cortex responds (within Agent Zero chat)**:
   ```
   Running health checks on backend services...
   ✓ PostgreSQL (healthy, 2ms)
   ✓ Faster-Whisper (healthy, 50ms)
   ✓ Crawl4AI (healthy, 30ms)
   ✓ Qdrant (healthy, 10ms)
   ✓ Redis (healthy, 5ms)
   
   All systems operational. Processing video...
   ```

3. **Cortex calls `video_orchestrator.download_and_transcribe(url)`**:
   - yt-dlp downloads video
   - Registers in PostgreSQL with status `transcribing`
   - Submits Celery task to Faster-Whisper
   - Waits for completion (polls DB every 5s, timeout 30min)
   - Retrieves transcript, stores in `/transcriptions/youtube/{video_id}/`

4. **Cortex calls `transcription_manager.clean_and_chunk(transcription_id)`**:
   - Removes filler words, cleans HTML, normalizes punctuation
   - Uses OpenRouter LLM to detect language + translate if needed
   - Splits into ~500-word chunks with semantic naming ("Part 1 of 3: Overview")
   - Stores chunks in PostgreSQL + Qdrant

5. **Cortex calls `fact_checker.extract_and_verify(transcript)`**:
   - Extracts claims using LLM
   - Cross-references against authority sources (Wikipedia, Snopes API, credibility DBs)
   - Stores claims + scores in PostgreSQL

6. **Cortex calls `utils.synthesize_guide()`**:
   - Uses OpenRouter to write comprehensive guide from transcript + fact-checks
   - Stores guide in PostgreSQL

7. **Cortex generates branch options**:
   ```
   Here's your comprehensive guide. You can now:
   1) Deep dive into Claim #3 about [specific topic]
   2) Explore related topic [X] from the database
   3) Generate an automation blueprint based on this guide
   4) Create a social media thread from key claims
   ```

8. **User selects option** → Cortex calls appropriate tool to execute

---

## 🔐 Error Handling & Recovery

**Principles**:
- **All errors are logged** to `cortex_errors` table with context
- **Cortex reports errors to user** in plain language
- **User can ask "Show me recent errors"** → Cortex queries error table and summarizes
- **Errors are diagnosed via Claude** → copy-paste error log to get fix

**Example Error Flow**:
```
Cortex: "Transcription failed. Running diagnostics..."
→ Calls error_logger.get_recent_errors(service='faster-whisper')
→ Returns: [{error_code: 'CUDA_OOM', message: '...', context: {...}}]
→ Summarizes to user: "GPU out of memory. Retrying with batch_size=1..."
→ If persistent: "Copy this error log and paste to Claude for diagnosis."
```

---

## 📦 Variables & Secrets Configuration

**`.a0proj/variables.env`** (Non-sensitive):
```
CORTEX_VERSION=1.0.0
BACKEND_NETWORK=cortex_net
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
REDIS_HOST=redis
REDIS_PORT=6379
QDRANT_HOST=qdrant
QDRANT_PORT=6333
FASTER_WHISPER_HOST=faster-whisper
FASTER_WHISPER_PORT=8001
CRAWL4AI_HOST=crawl4ai
CRAWL4AI_PORT=8002
OPENROUTER_API_URL=https://openrouter.ai/api/v1/chat/completions
AGENT_ZERO_MEMORY_LIMIT=16g
TRANSCRIPTION_CHUNK_SIZE_WORDS=500
TRANSCRIPTION_TIMEOUT_SECONDS=1800
```

**`.a0proj/secrets.env`** (Sensitive, added to .gitignore):
```
OPENROUTER_API_KEY=your_key_here
POSTGRES_PASSWORD=cortex_secure_2025
POSTGRES_USER=cortex_user
REDIS_PASSWORD=redis_secure_2025
QDRANT_API_KEY=qdrant_key_here
```

---

## ✅ Health Check Details

**On Cortex initialization**, runs comprehensive checks:

```python
# health_checker.py pseudo-code
health_report = {
    "timestamp": datetime.now(),
    "services": {}
}

for service in [postgres, redis, qdrant, faster_whisper, crawl4ai]:
    try:
        response = requests.get(f"http://{service.host}:{service.port}/health", timeout=5)
        if response.status_code == 200:
            health_report["services"][service.name] = {
                "status": "healthy",
                "response_time_ms": response.elapsed.total_seconds() * 1000
            }
    except Exception as e:
        health_report["services"][service.name] = {
            "status": "unhealthy",
            "error": str(e)
        }
        error_logger.log(service.name, str(e), severity="warning")

return health_report
```

If any service is down, Cortex alerts the user and suggests restart commands.

---

## 🚨 Common Scenarios & Solutions

### Scenario 1: User Uploads a 2-Hour Video
**Problem**: Transcription takes 45 min, video file bloats disk  
**Solution**:
- File stays in `/tmp/` during transcription (state tracked in PostgreSQL)
- Celery task polls every 30s; when done, status → `transcribed`
- Only then is file deleted
- User can check progress: "Cortex, what's the status of my transcription?"

### Scenario 2: Faster-Whisper GPU Memory Error
**Problem**: Large video, model runs out of VRAM  
**Solution**:
- Error logged to PostgreSQL
- Cortex detects `CUDA_OOM`, suggests retry with `batch_size=1`
- Auto-retries up to 3 times with exponential backoff
- If still fails, logs to error table; user can ask for diagnosis

### Scenario 3: User Wants to Inspect Recent Errors
**Problem**: System has been running; user suspects something went wrong  
**Solution**:
```
User: "Cortex, show me errors from today"
Cortex: 
  calls error_logger.get_errors(hours=24)
  → Returns: [
    {service: 'crawl4ai', message: 'Timeout fetching URL', severity: 'warning'},
    {service: 'postgres', message: 'Connection pool exhausted', severity: 'critical'}
  ]
  Presents summary to user
  User: "Copy this to Claude"
```

---

## 🔧 Docker Build & Run

**Prerequisites**:
- Docker + Docker Compose
- Agent Zero 1.7+ running with persistent volume at `/a0/usr/`
- 31GB+ RAM available (your setup)
- RTX 3090 for GPU services

**Build & Deploy**:
```bash
# 1. Copy cortex scaffold to Agent Zero projects folder
cp -r cortex-scaffold/ /path/to/agent-zero-volume/projects/cortex/

# 2. Update secrets
nano /path/to/agent-zero-volume/projects/cortex/.a0proj/secrets.env
# Fill in: OPENROUTER_API_KEY, DB password, etc.

# 3. Build backend stack
cd /path/to/agent-zero-volume/projects/cortex/src/
docker compose up -d

# 4. Wait for services to become healthy
docker ps  # Check all containers running
curl http://localhost:8000/health  # FastAPI gateway

# 5. Select Cortex in Agent Zero UI, send first message
# Cortex runs health checks automatically
```

---

## 📝 Implementation Checklist

- [ ] Copy cortex scaffold to `/a0/usr/projects/cortex/`
- [ ] Update `.a0proj/secrets.env` with real credentials
- [ ] Build Docker Compose stack: `docker compose up -d`
- [ ] Verify all services healthy: Check PostgreSQL, Redis, Qdrant, Faster-Whisper
- [ ] Register Cortex agent in Agent Zero: Create `/a0/agents/cortex/` folder + prompts
- [ ] Copy Python tools library: `/a0/usr/projects/cortex/src/cortex_tools/` → accessible to Agent Zero
- [ ] Create PostgreSQL tables: Run migration script
- [ ] Test: Paste YouTube URL to Cortex, verify health check + download + transcription pipeline
- [ ] Debug: Check error logs if anything fails

---

## 🎓 Next Steps After Deployment

1. **Test with a real YouTube video** (5-10 min, simple topic)
2. **Verify transcription storage** in `/data/transcriptions/youtube/{id}/`
3. **Query database** to confirm metadata is being logged
4. **Trigger a deliberate error** (e.g., stop Faster-Whisper service) and test error reporting
5. **Ask Cortex for errors** to verify error table query works
6. **Iterate on prompts** in `.a0proj/instructions/` based on actual behavior

---

## 📚 File Reference

| File | Purpose | Status |
|------|---------|--------|
| docker-compose.yml | Complete backend stack | ✅ Included |
| cortex-tools/ | Python tools library | ✅ Included |
| .a0proj/instructions/ | Cortex system prompts | ✅ Included |
| cortex-tools.yaml | Tool definitions | ✅ Included |
| DEPLOYMENT.md | Troubleshooting guide | ✅ Included |
| API-ENDPOINTS.md | Backend API reference | ✅ Included |
| TOOL-REFERENCE.md | Tool signatures + examples | ✅ Included |

---

**You are now ready to build. All files follow this architecture. No placeholders. No guessing. One shot.**
