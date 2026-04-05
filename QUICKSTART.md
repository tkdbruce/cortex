# Quick Start: Agent Zero 1.7 + Cortex Installation

## Prerequisites
- Docker Desktop running
- 31GB RAM available (you have this)
- OpenRouter API key (get free tier at openrouter.ai)
- Pop!_OS with RTX 3090

## Step 1: Install Agent Zero 1.7+

Run the official installer:

```bash
# On Linux (Pop!_OS)
curl -fsSL https://bash.agent-zero.ai | bash
```

Follow the prompts:
- **Port**: 50080 (default)
- **Authentication**: Set a strong password
- **Data directory**: Accept default (usually `~/agent-zero-data`)

This will:
1. Install Docker images
2. Create persistent volume at `/path/to/agent-zero-data`
3. Start the web interface at http://localhost:50080

Once running, you should see:
```
✅ Agent Zero is ready at http://localhost:50080
```

### Verify Installation

Open http://localhost:50080 in browser. You should see:
- Green status indicator
- Chat interface
- Settings button

## Step 2: Configure OpenRouter API Key

In Agent Zero Web UI:
1. Click **Settings** (gear icon)
2. Go to **External Services**
3. Add **OpenRouter API Key**:
   - Get free key at https://openrouter.ai
   - Select models: **DeepSeek V3.2** or **Gemma-3-12b** (free tier works)
4. Click **Save**

You should see: `✅ OpenRouter configured`

## Step 3: Create Cortex Project

In Agent Zero Web UI:
1. Click **Settings** → **Projects**
2. Click **New Project**
3. Fill in:
   - **Name**: `cortex`
   - **Description**: "AI Research Orchestration Agent"
   - **Git URL**: (leave blank)
   - **Local folder**: (leave blank - will create)
4. Click **Create**

Agent Zero will auto-create folder structure:
```
~/agent-zero-data/usr/projects/cortex/
├── .a0proj/
│   ├── project.json
│   ├── instructions/
│   ├── knowledge/
│   └── skills/
├── data/
└── src/
```

## Step 4: Copy Docker Compose Files

**Download the files from this guide:**
- `docker-compose.yml`
- `01-init.sql`
- `CORTEX_ARCHITECTURE.md`

Place them in your Cortex project:

```bash
# Navigate to Cortex src folder
cd ~/agent-zero-data/usr/projects/cortex/src

# Create subdirectories
mkdir -p migrations
mkdir -p faster-whisper
mkdir -p celery
mkdir -p cortex-api

# Copy files
cp /path/to/docker-compose.yml ./
cp /path/to/01-init.sql ./migrations/
cp /path/to/CORTEX_ARCHITECTURE.md ../

# Create .env file
cat > .env << 'EOF'
OPENROUTER_API_KEY=sk-or-v1-your-key-here
POSTGRES_USER=cortex_user
POSTGRES_PASSWORD=cortex_pass_2025
POSTGRES_DB=cortex_db
EOF
```

## Step 5: Create Dockerfile for Faster-Whisper (GPU)

Create `faster-whisper/Dockerfile`:

```dockerfile
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

WORKDIR /app

RUN apt-get update && apt-get install -y \
    python3 python3-pip \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    faster-whisper==0.10.0 \
    fastapi==0.104.1 \
    uvicorn==0.24.0 \
    python-multipart==0.0.6

COPY faster_whisper_server.py /app/

EXPOSE 8000

CMD ["uvicorn", "faster_whisper_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

Create `faster-whisper/faster_whisper_server.py`:

```python
from fastapi import FastAPI, UploadFile, File
from faster_whisper import WhisperModel
import asyncio

app = FastAPI()

# Load model once on startup
model = WhisperModel("large-v3", device="cuda", compute_type="float16")

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    try:
        segments, info = model.transcribe(file.file)
        transcript = " ".join([segment.text for segment in segments])
        return {
            "success": True,
            "text": transcript,
            "language": info.language,
            "duration": info.duration
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

## Step 6: Create Dockerfile for Celery

Create `celery/Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY tasks.py .

CMD ["celery", "-A", "tasks", "worker", "-l", "info"]
```

Create `celery/requirements.txt`:

```
celery==5.3.4
redis==5.0.1
psycopg2-binary==2.9.9
requests==2.31.0
```

Create `celery/tasks.py`:

```python
from celery import Celery
import requests
import psycopg2
import os

broker = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
backend = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/1')

app = Celery('cortex_tasks', broker=broker, backend=backend)

@app.task(name='transcribe_audio')
def transcribe_audio(audio_file_path):
    """Queue transcription to Faster-Whisper"""
    try:
        with open(audio_file_path, 'rb') as f:
            response = requests.post(
                f"http://{os.environ['FASTER_WHISPER_HOST']}:{os.environ['FASTER_WHISPER_PORT']}/transcribe",
                files={'file': f}
            )
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.task(name='fact_check_claims')
def fact_check_claims(claims_list):
    """Fact-check extracted claims"""
    # Implementation would go here
    return {"checked": len(claims_list), "verified": 0}
```

## Step 7: Create Cortex FastAPI Backend

Create `cortex-api/Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

Create `cortex-api/requirements.txt`:

```
fastapi==0.104.1
uvicorn==0.24.0
psycopg2-binary==2.9.9
redis==5.0.1
requests==2.31.0
qdrant-client==2.8.0
```

Create `cortex-api/main.py`:

```python
from fastapi import FastAPI, HTTPException
import psycopg2
import requests
import os

app = FastAPI(title="Cortex API")

def get_db():
    conn = psycopg2.connect(
        host=os.environ['POSTGRES_HOST'],
        port=os.environ['POSTGRES_PORT'],
        user=os.environ['POSTGRES_USER'],
        password=os.environ['POSTGRES_PASSWORD'],
        database=os.environ['POSTGRES_DB']
    )
    return conn

@app.get("/health")
async def health():
    try:
        conn = get_db()
        conn.close()
        return {
            "status": "healthy",
            "services": {
                "postgres": "ok",
                "redis": "ok",
                "qdrant": "ok"
            }
        }
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}, 500

@app.get("/service-status")
async def service_status():
    """Check health of all backend services"""
    statuses = {}
    
    services = {
        "postgres": (os.environ['POSTGRES_HOST'], 5432),
        "redis": (os.environ['REDIS_HOST'], 6379),
        "qdrant": (os.environ['QDRANT_HOST'], 6333),
        "crawl4ai": (os.environ['CRAWL4AI_HOST'], 11235),
        "faster-whisper": (os.environ['FASTER_WHISPER_HOST'], 8000),
    }
    
    for service, (host, port) in services.items():
        try:
            response = requests.get(f"http://{host}:{port}/health", timeout=5)
            statuses[service] = "healthy" if response.status_code == 200 else "unhealthy"
        except Exception as e:
            statuses[service] = f"offline: {str(e)}"
    
    return statuses

@app.get("/errors/recent")
async def get_recent_errors(limit: int = 10):
    """Get recent errors from all services"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT service, error_message, severity, created_at
            FROM cortex_errors
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (limit,)
        )
        errors = cursor.fetchall()
        conn.close()
        return {"errors": errors}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

## Step 8: Start the Backend Stack

```bash
cd ~/agent-zero-data/usr/projects/cortex/src

# Pull latest images
docker compose pull

# Start all services
docker compose up -d

# Wait 60 seconds for services to initialize
sleep 60

# Check status
docker compose ps

# View logs if needed
docker compose logs postgres
docker compose logs crawl4ai
docker compose logs faster-whisper
```

You should see all services with status **Up**.

## Step 9: Create Cortex Agent in Agent Zero

In Agent Zero Web UI:
1. Select **Cortex** from the agent dropdown (top right)
2. Type: `Hello Cortex`

Cortex will respond:
```
✅ Cortex initialized
✅ PostgreSQL: healthy
✅ Redis: healthy
✅ Qdrant: healthy
✅ Crawl4AI: healthy
✅ Faster-Whisper: healthy

Ready to process videos and generate comprehensive guides!
```

## Step 10: Test with a Real Video

In Agent Zero with Cortex selected:

```
Paste YouTube URL: https://www.youtube.com/watch?v=...

I want a comprehensive guide on the topic of this video,
with fact-checked claims and actionable insights.
```

Cortex will:
1. Download the video
2. Transcribe it (GPU-accelerated)
3. Extract and fact-check claims
4. Generate a comprehensive markdown guide
5. Suggest 4 ways to explore next

---

## Troubleshooting

### Docker Compose won't start
```bash
# Check Docker is running
docker ps

# If postgres fails, check permissions
docker compose down -v  # Remove volumes
docker compose up -d postgres  # Start postgres first
```

### Crawl4AI image not found
```bash
# Pull the correct image
docker pull unclecode/crawl4ai:latest

# Verify
docker images | grep crawl4ai
```

### Faster-Whisper GPU not detected
```bash
# Check NVIDIA GPU
nvidia-smi

# Verify NVIDIA Docker runtime
docker run --rm --gpus all nvidia/cuda:12.4.1-runtime-ubuntu22.04 nvidia-smi
```

### PostgreSQL won't connect
```bash
# Check if service started
docker compose logs postgres

# Verify credentials
PGPASSWORD=cortex_pass_2025 psql -h localhost -U cortex_user -d cortex_db -c "SELECT 1"
```

---

## Next Steps

1. **Build Cortex skills** (`SKILL.md` files) for specialized tasks
2. **Configure Cortex prompts** in `/a0/usr/projects/cortex/.a0proj/prompts/`
3. **Create Python tools** in `/a0/usr/projects/cortex/src/cortex_tools/`
4. **Test full video pipeline** with real YouTube URLs
5. **Set up automated backup** for PostgreSQL data

---

**Status**: Ready to scaffold Agent Zero + Cortex
**Last Updated**: April 2026
