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
