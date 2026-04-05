import requests
import os
import json

def call_openrouter(messages, model="deepseek/deepseek-chat", temperature=0.7):
    """Call OpenRouter API for LLM responses."""
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": messages,
            "temperature": temperature,
        },
        timeout=60,
    )
    return response.json()

def clean_transcript(text):
    """Remove filler words and clean transcript text."""
    fillers = ["um", "uh", "like", "you know", "so", "basically", "actually", "right", "okay"]
    for filler in fillers:
        text = text.replace(f" {filler} ", " ")
    return " ".join(text.split())

def chunk_text(text, max_words=500):
    """Split text into chunks of approximately max_words."""
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_words):
        chunk = " ".join(words[i:i + max_words])
        chunks.append(chunk)
    return chunks

if __name__ == "__main__":
    print("Cortex utils loaded")
