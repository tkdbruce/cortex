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
