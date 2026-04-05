from fastapi import FastAPI, UploadFile, File
from faster_whisper import WhisperModel
import os

app = FastAPI()

# Load model once on startup
device = os.getenv("DEVICE", "cpu")
compute_type = os.getenv("COMPUTE_TYPE", "int8")
model = WhisperModel("large-v3", device=device, compute_type=compute_type)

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
