import os
import json
import requests

def save_transcription(video_id, text, language="en"):
    """Save transcription text, persist to DB, chunk, and return metadata."""
    from cortex_tools.database_manager import get_connection
    conn = get_connection()
    cur = conn.cursor()
    words = text.split()
    cur.execute(
        "INSERT INTO transcriptions (video_id, full_text, language, word_count) VALUES (%s, %s, %s, %s) RETURNING id",
        (video_id, text, language, len(words))
    )
    transcription_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"transcription_id": transcription_id, "video_id": video_id, "word_count": len(words)}, default=str)

def save_chunks(transcription_id, text, chunk_size_words=500):
    """Split transcription into chunks and save to transcript_chunks table."""
    from cortex_tools.database_manager import get_connection
    words = text.split()
    chunks = []
    for i in range(0, len(words), chunk_size_words):
        chunk_words = words[i:i + chunk_size_words]
        chunk_text = " ".join(chunk_words)
        chunk_index = i // chunk_size_words
        chunks.append((transcription_id, chunk_index, chunk_text, len(chunk_words)))
    conn = get_connection()
    cur = conn.cursor()
    for chunk in chunks:
        cur.execute(
            "INSERT INTO transcript_chunks (transcription_id, chunk_index, text, word_count) VALUES (%s, %s, %s, %s) RETURNING id",
            chunk
        )
        cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"chunks_saved": len(chunks), "transcription_id": transcription_id}, default=str)

def get_transcription_status(video_id):
    """Get current transcription status for a specific video."""
    from cortex_tools.database_manager import get_connection
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT v.id, v.source_url, v.title, v.status, v.error_message,
                  t.id as transcription_id, t.word_count, t.language, t.created_at
           FROM videos v
           LEFT JOIN transcriptions t ON t.video_id = v.id
           WHERE v.id = %s""",
        (video_id,)
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Video {video_id} not found"})
    cols = [desc[0] for desc in cur.description]
    result = dict(zip(cols, row))
    cur.close()
    conn.close()
    return json.dumps(result, indent=2, default=str)

def get_transcription(transcription_id):
    """Retrieve full transcription by ID."""
    from cortex_tools.database_manager import get_connection
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, video_id, full_text, language, word_count, created_at FROM transcriptions WHERE id = %s", (transcription_id,))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Transcription {transcription_id} not found"})
    cols = [desc[0] for desc in cur.description]
    result = dict(zip(cols, row))
    cur.close()
    conn.close()
    return json.dumps(result, indent=2, default=str)

def get_chunks(transcription_id):
    """Retrieve all chunks for a transcription."""
    from cortex_tools.database_manager import get_connection
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, transcription_id, chunk_index, text, word_count, semantic_title, qdrant_point_id FROM transcript_chunks WHERE transcription_id = %s ORDER BY chunk_index",
        (transcription_id,)
    )
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def list_transcriptions(source_type=None, limit=10):
    """List available transcriptions."""
    from cortex_tools.database_manager import query_videos
    return query_videos(status="transcribed", limit=limit)

if __name__ == "__main__":
    print("Transcription manager loaded")
