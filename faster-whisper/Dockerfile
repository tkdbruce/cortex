FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    faster-whisper==1.0.3 \
    fastapi==0.104.1 \
    uvicorn==0.24.0 \
    python-multipart==0.0.6 \
    requests

COPY faster_whisper_server.py /app/

EXPOSE 8000

CMD ["uvicorn", "faster_whisper_server:app", "--host", "0.0.0.0", "--port", "8000"]
