# Cortex: The Orchestration Brain for AI-Powered Research Pipeline

## Architecture Overview

Cortex is a **comprehensive orchestration agent** that sits between the user-facing Agent Zero chat interface and your backend Docker infrastructure. It's the decision-making brain that coordinates video scraping, transcription, fact-checking, pattern recognition, and comprehensive guide generation.

```
┌─────────────────────────────────────────────────────────────────┐
│                      USER (Agent Zero Chat)                      │
│                   "Paste YouTube URL here"                       │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
         ┌─────────────────────────────────────┐
         │    CORTEX Agent (Orchestrator)      │
         │  - Intent classification            │
         │  - Routing decisions                │
         │  - Tool coordination                │
         │  - Error handling & logging         │
         └────┬─────────────────┬──────────────┘
              │                 │
    ┌─────────┘                 └────────────┐
    │                                        │
    ▼                                        ▼
┌──────────────────────┐        ┌───────────────────────┐
│  Backend Docker      │        │  PostgreSQL           │
│  Infrastructure      │        │  - Videos             │
│  - Crawl4AI (11235)  │        │  - Transcriptions     │
│  - Faster-Whisper    │        │  - Claims             │
│  - Redis (6379)      │        │  - Guides             │
│  - Qdrant (6333)     │        │  - Error logs         │
│  - Celery workers    │        │  - Patterns           │
└──────────────────────┘        └───────────────────────┘
         │                                 │
         └─────────────────┬───────────────┘
                           │
              ┌────────────▼────────────┐
              │  Shared Volumes        │
              │  /transcriptions/       │
              │  /data/postgres/       │
              └────────────────────────┘
```

## System Components

### 1. Agent Zero (Frontend)
- **Role**: User-facing chat interface
- **Port**: 50080 (default)
- **Container**: `agent0ai/agent-zero:latest`
- **Memory**: 16GB limit (from 31GB available)
- **Persistence**: Volume-mounted `/a0/usr/` for projects, memory, skills

### 2. Cortex Agent
- **Role**: Orchestration brain inside Agent Zero
- **Location**: `/a0/usr/projects/cortex/`
- **Architecture**: Agent Zero project with custom prompts, skills, tools
- **Features**:
  - Intent classification (video → research/fact-check/guide generation)
  - Routing logic to backend services
  - Health checks on startup
  - Error aggregation from all services
  - Tool definition and injection
  - State machine for file lifecycle management

### 3. Backend Docker Stack
Located in Cortex project (`/a0/usr/projects/cortex/src/docker-compose.yml`):

| Service | Port | Purpose | Image |
|---------|------|---------|-------|
| **postgres** | 5432 | Video, transcript, claim, guide storage | `postgres:15-alpine` |
| **redis** | 6379 | Job queue, caching | `redis:7-alpine` |
| **qdrant** | 6333 | Vector DB for semantic search | `qdrant/qdrant:latest` |
| **crawl4ai** | 11235 | Web scraping, HTML to markdown | `unclecode/crawl4ai:latest` |
| **faster-whisper** | 8000 | GPU-accelerated transcription | Custom (see below) |
| **celery-worker** | — | Async task processing | Custom (see below) |

### 4. Shared Storage
- **Transcriptions Volume**: `/transcriptions/`
  - `youtube/{video_id}/raw_transcript.txt`
  - `youtube/{video_id}/cleaned_transcript.txt`
  - `youtube/{video_id}/part_1_of_3.txt`
  - `youtube/{video_id}/metadata.json`
- **PostgreSQL Data**: `/data/postgres_v2/` (persistent)
- **Redis Persistence**: `/data/redis/` (optional)

---

## Quick Start

### Step 1: Install Agent Zero 1.7+

```bash
# Run the official Agent Zero installer
curl -fsSL https://bash.agent-zero.ai | bash

# Follow the prompts to set port (recommend 50080) and authentication
# Once running, access at http://localhost:50080
```

**Note**: Ensure you have:
- Docker & Docker Desktop running
- 31GB RAM available (you have this)
- OpenRouter API key configured in Agent Zero settings

### Step 2: Create Cortex Project Structure

In Agent Zero web UI:
1. Click **Settings** → **Projects**
2. Click **New Project**
3. Name: `cortex`
4. Git URL: (leave blank for local project)
5. Click **Create**

This auto-generates: `/a0/usr/projects/cortex/.a0proj/`

### Step 3: Deploy Backend Docker Stack

Copy the `docker-compose.yml` provided below into:
```
/a0/usr/projects/cortex/src/docker-compose.yml
```

Then:
```bash
cd /a0/usr/projects/cortex/src/
docker compose up -d

# Wait 30-60 seconds for all services to start
# Check health:
docker compose ps
```

### Step 4: Configure Cortex Project Instructions

Copy the project instructions (`.a0proj/instructions/01-cortex-mission.md` etc.) into:
```
/a0/usr/projects/cortex/.a0proj/instructions/
```

Then restart Agent Zero or reload the Cortex project.

### Step 5: Test Cortex

In Agent Zero:
1. Select **Cortex** from the agent dropdown
2. Type: `Hello Cortex`
3. Cortex will:
   - Perform health checks on all backend services
   - Report which are online/offline
   - List available tools

---

## Cortex Workflow: Video → Guide

### Example User Request
```
User: "Here's a YouTube URL: https://www.youtube.com/watch?v=XYZ123
I want a comprehensive guide on this topic with fact-checked claims."
```

### Cortex Decision Flow

1. **Intent Classification**
   - Cortex recognizes: `video_input` + `guide_generation` + `fact_checking`
   - Calls OpenRouter (Gemma-3-12b or DeepSeek V3.2) to understand context

2. **Routing Decision**
   ```
   Intent: video_research_with_validation
   Tools: [VideoDownloader, TranscriptionOrchestrator, LanguageDetector, 
           FactChecker, VectorStorer, GuideBuilder]
   ```

3. **Execution Pipeline**
   ```
   a) VideoDownloader (yt-dlp)
      └─> Download → Store in /transcriptions/youtube/{video_id}/
      └─> DB: INSERT videos (url, status='downloading')
   
   b) TranscriptionOrchestrator
      └─> Check: Does transcript exist in PostgreSQL?
      └─> If no: Queue Celery task → Faster-Whisper GPU
      └─> Wait for completion signal
      └─> DB: INSERT transcriptions
   
   c) LanguageDetector + Translator
      └─> If non-English: Translate via OpenRouter
      └─> DB: UPDATE transcriptions (language, translated=true)
   
   d) VideoSplitter (if > 500 words)
      └─> Split into semantic chunks
      └─> Label: "Part 1 of 3: Introduction", "Part 2 of 3: Deep Dive"
      └─> Store each chunk in PostgreSQL + Qdrant vectors
   
   e) FactChecker
      └─> Extract claims from transcript
      └─> Cross-check against Wikipedia, Snopes (free tier)
      └─> Score credibility (0-100)
      └─> Store in claims table
   
   f) VectorStorer
      └─> Chunk transcript semantically
      └─> Generate embeddings (via Qdrant)
      └─> Query later: "Find all claims about topic X"
   
   g) GuideBuilder
      └─> Synthesize transcript + fact-checks + related research
      └─> Generate markdown report
      └─> Store in guides table
   
   h) BranchGenerator
      └─> Analyze gaps in guide
      └─> Suggest 4 next steps:
         1) Deep dive into claim A
         2) Explore related topic B
         3) Create automation blueprint
         4) Generate social thread
   ```

4. **Output to User**
   ```
   Cortex: "Research complete! Here's your guide...
   
   What would you like to do next?
   1. Deep dive into Claim #3 (credibility: 62%)
   2. Explore 'Related Topic: Advanced Techniques'
   3. Generate an automation blueprint
   4. Create a Twitter thread from this guide
   
   (You can also ask for any specific information from the database)"
   ```

---

## Critical File Lifecycle Management

**Problem You've Hit Before**: Videos linger on disk, transcription fails to complete, then file is deleted too early.

**Cortex Solution**: State machine in PostgreSQL

```sql
CREATE TABLE videos (
  id UUID PRIMARY KEY,
  url VARCHAR,
  title VARCHAR,
  file_path VARCHAR,
  status VARCHAR,  -- downloading → queued_for_transcription → transcribing → transcribed → cleaned_up
  downloaded_at TIMESTAMP,
  deleted_at TIMESTAMP,
  retry_count INT DEFAULT 0
);
```

**Lifecycle**:
```
1. User: "Paste URL"
2. Cortex: status='downloading' → yt-dlp starts
3. Download complete → status='queued_for_transcription'
4. Celery picks up → status='transcribing'
5. Faster-Whisper completes → POST /callback (update status='transcribed')
6. Cortex checks: Is transcription confirmed in DB? YES
7. Cortex checks: Is data in PostgreSQL + Qdrant? YES
8. ONLY NOW: Delete /transcriptions/youtube/{video_id}/ → status='cleaned_up'

If at any step a task fails:
- Retry logic: re-queue Celery task (max 3 retries)
- Don't delete file until status='transcribed' is confirmed
```

---

## Tool Arsenal: What Cortex Can Call

### Local Tools (Cortex calls directly via code_execution_tool)
1. **VideoDownloader** (yt-dlp wrapper)
   ```python
   def download_video(url: str) -> dict:
       """Download YouTube video, return file path + metadata"""
   ```

2. **LanguageDetector** (textblob or langdetect)
   ```python
   def detect_language(text: str) -> str:
       """Return language code: 'en', 'es', 'fr', etc."""
   ```

3. **TranscriptionStatusChecker**
   ```python
   def check_transcript_exists(video_id: str) -> bool:
       """Query PostgreSQL: does transcript exist?"""
   ```

4. **DatabaseQueryTool**
   ```python
   def query_cortex_db(sql: str, params: dict) -> list:
       """Execute query against PostgreSQL"""
   ```

5. **ErrorLogger**
   ```python
   def log_error(service: str, error_msg: str, traceback: str):
       """Insert into cortex_errors table"""
   ```

### Backend Tools (Cortex calls via HTTP to Docker services)

1. **Crawl4AI** (`POST http://localhost:11235/crawl`)
   ```
   Request: { "urls": ["https://..."], "crawler_config": {...} }
   Response: { "urls_data": [...], "cleaned_html": "..." }
   ```

2. **Faster-Whisper** (Celery async task)
   ```
   Queue task: celery_app.send_task('transcribe_audio', args=[audio_file_path])
   Poll: Check PostgreSQL for status='transcribed'
   ```

3. **Qdrant Vector DB** (`POST http://localhost:6333/collections/...`)
   ```
   Insert vectors for semantic search
   ```

---

## PostgreSQL Schema

```sql
-- Videos
CREATE TABLE videos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  url VARCHAR UNIQUE NOT NULL,
  title VARCHAR,
  channel VARCHAR,
  duration_seconds INT,
  file_path VARCHAR,
  status VARCHAR DEFAULT 'downloading',
  downloaded_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

-- Transcriptions
CREATE TABLE transcriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id UUID REFERENCES videos(id),
  content TEXT NOT NULL,
  language VARCHAR DEFAULT 'en',
  translated BOOLEAN DEFAULT false,
  language_model_used VARCHAR,
  chunks_count INT,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Transcript chunks (for large videos > 500 words)
CREATE TABLE transcript_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transcription_id UUID REFERENCES transcriptions(id),
  chunk_number INT,
  part_label VARCHAR,  -- "Part 1 of 3: Introduction"
  content TEXT NOT NULL,
  word_count INT,
  vector_stored BOOLEAN DEFAULT false,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Claims extracted from transcripts
CREATE TABLE claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transcript_chunk_id UUID REFERENCES transcript_chunks(id),
  claim_text TEXT NOT NULL,
  fact_check_status VARCHAR,  -- verified, disputed, unverified
  credibility_score INT,  -- 0-100
  sources JSONB,  -- Array of credibility source URLs
  created_at TIMESTAMP DEFAULT NOW()
);

-- Generated guides
CREATE TABLE guides (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  primary_video_id UUID REFERENCES videos(id),
  title VARCHAR,
  content TEXT,  -- Markdown
  created_at TIMESTAMP DEFAULT NOW()
);

-- Branch suggestions for user
CREATE TABLE branch_suggestions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  guide_id UUID REFERENCES guides(id),
  option_number INT,
  title VARCHAR,
  description TEXT,
  reasoning TEXT
);

-- Centralized error logging
CREATE TABLE cortex_errors (
  id SERIAL PRIMARY KEY,
  service VARCHAR,  -- 'crawl4ai', 'faster-whisper', 'postgres', etc.
  error_message TEXT,
  stack_trace TEXT,
  severity VARCHAR,  -- 'info', 'warning', 'error', 'critical'
  context JSONB,  -- Additional context
  created_at TIMESTAMP DEFAULT NOW()
);
```

---

## Troubleshooting & Error Recovery

### Health Check on Startup
When you select Cortex and say "Hello":

```python
# Cortex checks:
services_status = {
    "PostgreSQL": check_port(5432),
    "Redis": check_port(6379),
    "Qdrant": check_port(6333),
    "Crawl4AI": check_port(11235),
    "Faster-Whisper": check_port(8000),
}

# If any fail:
for service, status in services_status.items():
    if not status:
        log_error(f"{service} is DOWN - restart with: docker compose up -d")
        
return services_status
```

### Common Issues

**Issue**: Crawl4AI image pull fails
```
Solution: Image is unclecode/crawl4ai:latest, not uncloudedai/crawl4ai
docker pull unclecode/crawl4ai:latest
```

**Issue**: PostgreSQL connection refused
```
Solution: Ensure postgres container is running:
docker compose logs postgres
docker compose restart postgres
```

**Issue**: Transcription never completes
```
Solution: 
1. Check Celery task queue: docker compose logs celery-worker
2. Check Faster-Whisper GPU: docker compose logs faster-whisper
3. Query DB: SELECT * FROM videos WHERE status='transcribing'
4. If stuck > 5 min, kill task and retry:
   UPDATE videos SET status='queued_for_transcription' WHERE id='...'
```

**Issue**: "Need to retrieve errors from the database"
```
Solution: Ask Cortex: "Show me the last 10 errors in the system"
Cortex will:
1. Query cortex_errors table
2. Format human-readable summary
3. Suggest fixes based on severity
```

---

## Environment Variables

Create `.env` in your Cortex project root:

```bash
# OpenRouter API key (required for Cortex LLM reasoning)
OPENROUTER_API_KEY=sk-or-v1-...

# PostgreSQL
POSTGRES_USER=cortex_user
POSTGRES_PASSWORD=cortex_pass_2025
POSTGRES_DB=cortex_db
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# Redis
REDIS_HOST=redis
REDIS_PORT=6379

# Qdrant
QDRANT_HOST=qdrant
QDRANT_PORT=6333

# Crawl4AI
CRAWL4AI_HOST=crawl4ai
CRAWL4AI_PORT=11235

# Faster-Whisper
WHISPER_HOST=faster-whisper
WHISPER_PORT=8000

# Agent Zero (for Cortex to know its own port)
AGENT_ZERO_PORT=50080
AGENT_ZERO_HOST=host.docker.internal

# Cortex settings
CORTEX_MAX_VIDEO_DURATION=3600  # seconds
CORTEX_CHUNK_SIZE_WORDS=500
CORTEX_MAX_RETRIES=3
CORTEX_ERROR_LOG_RETENTION_DAYS=30
```

---

## What's Next

Once you have Cortex running:

1. **Build Cortex Skills**: SKILL.md files for each specialized ability
   - `video_researcher.md`
   - `fact_checker.md`
   - `guide_builder.md`
   - `pattern_analyzer.md`

2. **Create Agent Prompts**: System prompts for Cortex's decision-making
   - Intent classification
   - Tool routing logic
   - Error handling behavior

3. **Deploy Python Tools**: Cortex tool implementations
   - Video downloader
   - Transcription orchestrator
   - Database helpers
   - Error aggregation

4. **Test Full Pipeline**: End-to-end video → guide workflow

5. **Scaling**: Multi-project setup, parallel processing, scheduled tasks

---

## Key Files Location

| File | Path |
|------|------|
| This doc | `/a0/usr/projects/cortex/README-CORTEX-ARCHITECTURE.md` |
| Docker Compose | `/a0/usr/projects/cortex/src/docker-compose.yml` |
| Project Instructions | `/a0/usr/projects/cortex/.a0proj/instructions/` |
| Cortex Skills | `/a0/usr/projects/cortex/.a0proj/skills/` |
| Prompts | `/a0/usr/projects/cortex/.a0proj/prompts/` |
| Python Tools | `/a0/usr/projects/cortex/src/cortex_tools/` |
| Transcriptions | `/transcriptions/` (mounted volume) |

---

**Last Updated**: April 2026
**Status**: Production Scaffold (Ready for Agent Zero Integration)
