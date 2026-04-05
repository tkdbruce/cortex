"""Video Manager - Full CRUD for the videos table."""
import json
import os

def _get_db():
    from cortex_tools.database_manager import get_connection
    return get_connection()

def create_video(source_url, source_type="youtube", title=None, description=None, duration_seconds=None):
    """Register a new video in the database."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO videos (source_url, source_type, title, description, duration_seconds, status) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (source_url, source_type, title, description, duration_seconds, "pending")
    )
    video_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"video_id": video_id, "source_url": source_url, "status": "pending"}, default=str)

def get_video(video_id):
    """Get full video details by ID."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, source_url, source_type, title, description, duration_seconds, status, file_path, transcript_path, language, created_at, updated_at, completed_at, error_message FROM videos WHERE id = %s",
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

def get_video_with_transcript(video_id):
    """Get video joined with its latest transcription."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        """SELECT v.id, v.source_url, v.title, v.status, v.duration_seconds,
                  t.id as transcription_id, t.full_text, t.word_count, t.language, t.created_at as transcribed_at
           FROM videos v
           LEFT JOIN transcriptions t ON t.video_id = v.id
           WHERE v.id = %s
           ORDER BY t.id DESC LIMIT 1""",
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

def get_video_with_guides(video_id):
    """Get video with all its guides and branch suggestions."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, source_url, title, status FROM videos WHERE id = %s", (video_id,))
    video_row = cur.fetchone()
    if not video_row:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Video {video_id} not found"})
    
    result = {"video": dict(zip(["id", "source_url", "title", "status"], video_row))}
    
    cur.execute("SELECT id, title, format, word_count, created_at FROM guides WHERE video_id = %s ORDER BY created_at DESC", (video_id,))
    guides = [dict(zip(["id", "title", "format", "word_count", "created_at"], row)) for row in cur.fetchall()]
    result["guides"] = guides
    
    guide_ids = [g["id"] for g in guides]
    if guide_ids:
        placeholders = ",".join(["%s"] * len(guide_ids))
        cur.execute(f"SELECT id, guide_id, suggestion_text, suggestion_type, priority FROM branch_suggestions WHERE guide_id IN ({placeholders}) ORDER BY priority DESC", guide_ids)
        suggestions = [dict(zip(["id", "guide_id", "suggestion_text", "suggestion_type", "priority"], row)) for row in cur.fetchall()]
        result["branch_suggestions"] = suggestions
    else:
        result["branch_suggestions"] = []
    
    cur.close()
    conn.close()
    return json.dumps(result, indent=2, default=str)

def list_videos(status=None, source_type=None, limit=20):
    """List videos with optional filters."""
    conn = _get_db()
    cur = conn.cursor()
    query = "SELECT id, source_url, source_type, title, status, duration_seconds, created_at, completed_at, error_message FROM videos WHERE 1=1"
    params = []
    if status:
        query += " AND status = %s"
        params.append(status)
    if source_type:
        query += " AND source_type = %s"
        params.append(source_type)
    query += " ORDER BY created_at DESC LIMIT %s"
    params.append(limit)
    cur.execute(query, params)
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def update_video(video_id, **fields):
    """
    Update any field(s) on a video record.
    
    Valid fields: source_url, source_type, title, description, duration_seconds,
                  status, file_path, transcript_path, language, error_message
    """
    valid_fields = {"source_url", "source_type", "title", "description", "duration_seconds",
                    "status", "file_path", "transcript_path", "language", "error_message"}
    updates = {k: v for k, v in fields.items() if k in valid_fields}
    if not updates:
        return json.dumps({"error": f"No valid fields to update. Valid: {valid_fields}"})
    
    updates["updated_at"] = "NOW()"
    set_clause = ", ".join([f"{k} = %s" for k in updates.keys()])
    values = list(updates.values()) + [video_id]
    
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(f"UPDATE videos SET {set_clause} WHERE id = %s", values)
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"video_id": video_id, "updated_fields": list(updates.keys())}, default=str)

def delete_video(video_id, cascade=False):
    """
    Delete a video record.
    
    Args:
        video_id: Video ID
        cascade: If True, also delete transcriptions, chunks, claims, guides, and suggestions
    """
    conn = _get_db()
    cur = conn.cursor()
    if cascade:
        cur.execute("DELETE FROM videos WHERE id = %s", (video_id,))
    else:
        cur.execute("UPDATE videos SET status = 'deleted' WHERE id = %s", (video_id,))
    deleted = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"deleted": deleted > 0, "video_id": video_id, "cascade": cascade})

def get_video_stats():
    """Get aggregate statistics about all videos."""
    conn = _get_db()
    cur = conn.cursor()
    
    cur.execute("SELECT COUNT(*) FROM videos")
    total = cur.fetchone()[0]
    
    cur.execute("SELECT status, COUNT(*) FROM videos GROUP BY status")
    by_status = {row[0]: row[1] for row in cur.fetchall()}
    
    cur.execute("SELECT source_type, COUNT(*) FROM videos GROUP BY source_type")
    by_source = {row[0]: row[1] for row in cur.fetchall()}
    
    cur.execute("SELECT AVG(duration_seconds) FROM videos WHERE duration_seconds IS NOT NULL")
    avg_duration = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(DISTINCT g.video_id) FROM guides g")
    with_guides = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(DISTINCT t.video_id) FROM transcriptions t")
    with_transcripts = cur.fetchone()[0]
    
    cur.close()
    conn.close()
    
    return json.dumps({
        "total_videos": total,
        "by_status": by_status,
        "by_source_type": by_source,
        "avg_duration_seconds": round(avg_duration, 1) if avg_duration else None,
        "videos_with_guides": with_guides,
        "videos_with_transcripts": with_transcripts,
    }, indent=2, default=str)

if __name__ == "__main__":
    print("Video Manager loaded")
