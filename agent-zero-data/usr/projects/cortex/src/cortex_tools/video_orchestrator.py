import os
import json
import time
import requests

def download_video(url, output_dir="/a0/usr/projects/cortex/data/transcriptions/youtube"):
    """Download video using yt-dlp and register in DB."""
    import subprocess
    os.makedirs(output_dir, exist_ok=True)
    result = subprocess.run(
        ["yt-dlp", "-o", f"{output_dir}/%(title)s.%(ext)s", url],
        capture_output=True, text=True, timeout=300
    )
    if result.returncode == 0:
        return json.dumps({"status": "downloaded", "output": output_dir})
    return json.dumps({"status": "failed", "error": result.stderr})

def submit_transcription(video_path, model="large-v3"):
    """Submit video to Faster-Whisper for transcription."""
    host = os.getenv("FASTER_WHISPER_HOST", "localhost")
    port = os.getenv("FASTER_WHISPER_PORT", "8000")
    timeout = int(os.getenv("TRANSCRIPTION_TIMEOUT_SECONDS", "1800"))
    
    with open(video_path, "rb") as f:
        response = requests.post(
            f"http://{host}:{port}/transcribe",
            files={"file": f},
            timeout=timeout
        )
    return response.json()

def process_youtube_url(url):
    """Full pipeline: download → transcribe → return result."""
    result = download_video(url)
    data = json.loads(result)
    if data["status"] != "downloaded":
        return json.dumps({"status": "failed", "step": "download", "error": data.get("error")})
    
    # Find the downloaded file
    output_dir = "/a0/usr/projects/cortex/data/transcriptions/youtube"
    files = os.listdir(output_dir)
    if not files:
        return json.dumps({"status": "failed", "step": "find_file", "error": "No files found"})
    
    video_path = os.path.join(output_dir, files[-1])
    transcript = submit_transcription(video_path)
    return json.dumps({"status": "complete", "transcript": transcript})

if __name__ == "__main__":
    print("Video orchestrator loaded")
