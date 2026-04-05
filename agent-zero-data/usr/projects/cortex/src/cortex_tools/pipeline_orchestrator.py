"""Pipeline Orchestrator - Full 10-step video-to-guide pipeline with error handling and status tracking."""
import json
import os
import time
import requests
from datetime import datetime

def _get_db():
    from cortex_tools.database_manager import get_connection
    return get_connection()

def _log_error(service, message, severity="error", context=None):
    from cortex_tools.error_logger import log_error
    return log_error(service, message, severity, context_data=context)

def _update_video(video_id, status, error_message=None):
    from cortex_tools.database_manager import update_video_status
    return update_video_status(video_id, status, error_message)

def _get_video(video_id):
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, source_url, source_type, title, status, duration_seconds FROM videos WHERE id = %s", (video_id,))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return None
    result = dict(zip(["id", "source_url", "source_type", "title", "status", "duration_seconds"], row))
    cur.close()
    conn.close()
    return result

def _estimate_transcription_time(duration_seconds):
    """Estimate transcription time based on video duration.
    Rough ratio: 1 hour of video takes ~15 minutes to transcribe on GPU, ~1 hour on CPU."""
    device = os.getenv("WHISPER_DEVICE", "cpu")
    if device == "cuda":
        ratio = 0.25  # 15 min per hour
    else:
        ratio = 1.0  # 1:1 on CPU
    est_seconds = duration_seconds * ratio
    minutes = est_seconds / 60
    if minutes < 1:
        return f"~{int(est_seconds)} seconds"
    elif minutes < 60:
        return f"~{int(minutes)} minutes"
    else:
        return f"~{minutes/60:.1f} hours"

def run_full_pipeline(url, source_type="youtube", auto_fact_check=True, auto_synthesize=True):
    """
    Execute the full 10-step pipeline for a YouTube/video URL.

    Steps:
    1. Download video via yt-dlp
    2. Register in DB (status="downloading")
    3. Transcribe via Faster-Whisper
    4. Clean transcript
    5. Save transcription to DB
    6. Chunk into ~500-word segments
    7. Upload chunks to Qdrant
    8. Extract and fact-check claims
    9. Synthesize guide
    10. Generate branch options

    Args:
        url: YouTube or video URL
        source_type: "youtube", "direct", etc.
        auto_fact_check: Automatically extract and fact-check claims
        auto_synthesize: Automatically generate guide after transcription

    Returns:
        dict with pipeline status, guide_id, and branch options
    """
    pipeline = {
        "url": url,
        "source_type": source_type,
        "started_at": datetime.now().isoformat(),
        "steps": {},
        "status": "running",
        "video_id": None,
        "guide_id": None,
    }

    # Step 1-2: Download and register video
    pipeline["steps"]["download"] = {"status": "running", "step": 1}
    try:
        from cortex_tools.video_orchestrator import download_video
        download_result = json.loads(download_video(url))
        if download_result.get("error"):
            raise RuntimeError(f"Download failed: {download_result['error']}")

        file_path = download_result.get("file_path", "")
        title = download_result.get("title", os.path.basename(file_path))
        duration = download_result.get("duration", 0)

        # Register in DB
        conn = _get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO videos (source_url, source_type, title, duration_seconds, status, file_path) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (url, source_type, title, duration, "downloading", file_path)
        )
        video_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()

        pipeline["video_id"] = video_id
        pipeline["steps"]["download"] = {"status": "completed", "step": 1, "video_id": video_id, "title": title, "duration": duration}
    except Exception as e:
        pipeline["steps"]["download"] = {"status": "failed", "step": 1, "error": str(e)}
        _log_error("pipeline", f"Download failed for {url}", "critical", {"url": url, "error": str(e)})
        pipeline["status"] = "failed"
        pipeline["failed_at_step"] = 1
        return json.dumps(pipeline, indent=2, default=str)

    # Step 3: Transcribe
    pipeline["steps"]["transcribe"] = {"status": "running", "step": 3}
    _update_video(video_id, "transcribing")
    try:
        from cortex_tools.video_orchestrator import submit_transcription
        est_time = _estimate_transcription_time(duration) if duration else "unknown"
        pipeline["steps"]["transcribe"]["estimated_time"] = est_time

        transcribe_result = json.loads(submit_transcription(file_path))
        if transcribe_result.get("error"):
            raise RuntimeError(f"Transcription failed: {transcribe_result['error']}")

        transcript_text = transcribe_result.get("text", "")
        if not transcript_text:
            raise RuntimeError("Transcription returned empty text")

        pipeline["steps"]["transcribe"] = {
            "status": "completed", "step": 3,
            "word_count": len(transcript_text.split()),
            "estimated_time": est_time,
        }
    except Exception as e:
        pipeline["steps"]["transcribe"] = {"status": "failed", "step": 3, "error": str(e)}
        _log_error("pipeline", f"Transcription failed for video {video_id}", "critical", {"video_id": video_id, "error": str(e)})
        _update_video(video_id, "transcription_failed", str(e))
        pipeline["status"] = "failed"
        pipeline["failed_at_step"] = 3
        return json.dumps(pipeline, indent=2, default=str)

    # Step 4-5: Clean and save transcription
    pipeline["steps"]["save_transcription"] = {"status": "running", "step": 5}
    try:
        from cortex_tools.utils import clean_transcript
        cleaned = clean_transcript(transcript_text)

        from cortex_tools.transcription_manager import save_transcription, save_chunks
        save_result = json.loads(save_transcription(video_id, cleaned))
        transcription_id = save_result.get("transcription_id")

        pipeline["steps"]["save_transcription"] = {
            "status": "completed", "step": 5,
            "transcription_id": transcription_id,
            "word_count": len(cleaned.split()),
        }
    except Exception as e:
        pipeline["steps"]["save_transcription"] = {"status": "failed", "step": 5, "error": str(e)}
        _log_error("pipeline", f"Failed to save transcription for video {video_id}", "error", {"video_id": video_id, "error": str(e)})
        _update_video(video_id, "transcription_save_failed", str(e))
        pipeline["status"] = "failed"
        pipeline["failed_at_step"] = 5
        return json.dumps(pipeline, indent=2, default=str)

    # Step 6: Chunk transcript
    pipeline["steps"]["chunk"] = {"status": "running", "step": 6}
    try:
        chunk_result = json.loads(save_chunks(transcription_id, cleaned))
        pipeline["steps"]["chunk"] = {
            "status": "completed", "step": 6,
            "chunks_saved": chunk_result.get("chunks_saved", 0),
        }
    except Exception as e:
        pipeline["steps"]["chunk"] = {"status": "failed", "step": 6, "error": str(e)}
        _log_error("pipeline", f"Failed to chunk transcription {transcription_id}", "error", {"transcription_id": transcription_id, "error": str(e)})
        pipeline["status"] = "failed"
        pipeline["failed_at_step"] = 6
        return json.dumps(pipeline, indent=2, default=str)

    # Step 7: Upload chunks to Qdrant
    pipeline["steps"]["vectorize"] = {"status": "running", "step": 7}
    try:
        from cortex_tools.transcription_manager import get_chunks
        chunks_data = json.loads(get_chunks(transcription_id))
        if isinstance(chunks_data, list) and len(chunks_data) > 0:
            from cortex_tools.vector_store import upsert_points
            points = []
            for chunk in chunks_data:
                points.append({
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "payload": {
                        "video_id": video_id,
                        "transcription_id": transcription_id,
                        "chunk_index": chunk["chunk_index"],
                        "word_count": chunk["word_count"],
                        "semantic_title": chunk.get("semantic_title", ""),
                    }
                })
            upsert_result = json.loads(upsert_points(points))
            pipeline["steps"]["vectorize"] = {
                "status": "completed", "step": 7,
                "points_upserted": upsert_result.get("count", 0),
            }
        else:
            pipeline["steps"]["vectorize"] = {"status": "skipped", "step": 7, "reason": "No chunks to vectorize"}
    except Exception as e:
        pipeline["steps"]["vectorize"] = {"status": "failed", "step": 7, "error": str(e)}
        _log_error("pipeline", f"Failed to vectorize chunks for transcription {transcription_id}", "warning", {"transcription_id": transcription_id, "error": str(e)})

    # Step 8: Fact-check claims
    if auto_fact_check:
        pipeline["steps"]["fact_check"] = {"status": "running", "step": 8}
        try:
            from cortex_tools.fact_checker import extract_claims, verify_claim
            claims = json.loads(extract_claims(cleaned))
            verified = []
            for claim in claims.get("claims", [])[:10]:  # Limit to first 10 for speed
                verification = json.loads(verify_claim(claim.get("text", "")))
                verified.append({**claim, "verification": verification})

            # Save claims to DB
            conn = _get_db()
            cur = conn.cursor()
            for i, chunk in enumerate(chunks_data if isinstance(chunks_data, list) else []):
                if i < len(claims.get("claims", [])):
                    c = claims["claims"][i]
                    v = verified[i] if i < len(verified) else {}
                    cur.execute(
                        "INSERT INTO claims (chunk_id, claim_text, claim_type, confidence_score, fact_check_status, fact_check_result) VALUES (%s, %s, %s, %s, %s, %s)",
                        (chunk["id"], c.get("text", ""), c.get("type", "factual"), c.get("confidence", 0.5), v.get("status", "pending"), json.dumps(v))
                    )
            conn.commit()
            cur.close()
            conn.close()

            pipeline["steps"]["fact_check"] = {
                "status": "completed", "step": 8,
                "claims_extracted": len(claims.get("claims", [])),
                "claims_verified": len(verified),
            }
        except Exception as e:
            pipeline["steps"]["fact_check"] = {"status": "failed", "step": 8, "error": str(e)}
            _log_error("pipeline", f"Fact-check failed for video {video_id}", "warning", {"video_id": video_id, "error": str(e)})
    else:
        pipeline["steps"]["fact_check"] = {"status": "skipped", "step": 8}

    # Step 9: Synthesize guide
    if auto_synthesize:
        pipeline["steps"]["synthesize"] = {"status": "running", "step": 9}
        try:
            from cortex_tools.guide_synthesizer import synthesize_guide
            guide_result = json.loads(synthesize_guide(video_id))
            guide_id = guide_result.get("guide_id")

            pipeline["steps"]["synthesize"] = {
                "status": "completed", "step": 9,
                "guide_id": guide_id,
                "title": guide_result.get("title", ""),
                "word_count": guide_result.get("word_count", 0),
            }
            pipeline["guide_id"] = guide_id
        except Exception as e:
            pipeline["steps"]["synthesize"] = {"status": "failed", "step": 9, "error": str(e)}
            _log_error("pipeline", f"Guide synthesis failed for video {video_id}", "warning", {"video_id": video_id, "error": str(e)})
    else:
        pipeline["steps"]["synthesize"] = {"status": "skipped", "step": 9}

    # Step 10: Generate branch options
    if pipeline.get("guide_id"):
        pipeline["steps"]["branch"] = {"status": "running", "step": 10}
        try:
            from cortex_tools.guide_synthesizer import generate_branch_options
            branch_result = json.loads(generate_branch_options(pipeline["guide_id"]))
            pipeline["steps"]["branch"] = {
                "status": "completed", "step": 10,
                "suggestions": branch_result.get("suggestions", []),
            }
        except Exception as e:
            pipeline["steps"]["branch"] = {"status": "failed", "step": 10, "error": str(e)}
            _log_error("pipeline", f"Branch generation failed for guide {pipeline['guide_id']}", "info", {"guide_id": pipeline["guide_id"], "error": str(e)})
    else:
        pipeline["steps"]["branch"] = {"status": "skipped", "step": 10}

    # Final status
    _update_video(video_id, "completed")
    pipeline["status"] = "completed"
    pipeline["completed_at"] = datetime.now().isoformat()

    return json.dumps(pipeline, indent=2, default=str)

def get_pipeline_status(video_id):
    """Get the current pipeline status for a video."""
    video = _get_video(video_id)
    if not video:
        return json.dumps({"error": f"Video {video_id} not found"})

    conn = _get_db()
    cur = conn.cursor()

    # Get transcription info
    cur.execute("SELECT id, word_count FROM transcriptions WHERE video_id = %s ORDER BY id DESC LIMIT 1", (video_id,))
    trans_row = cur.fetchone()
    transcription_id = trans_row[0] if trans_row else None

    # Get chunks count
    chunks_count = 0
    if transcription_id:
        cur.execute("SELECT COUNT(*) FROM transcript_chunks WHERE transcription_id = %s", (transcription_id,))
        chunks_count = cur.fetchone()[0]

    # Get claims count
    claims_count = 0
    if transcription_id:
        cur.execute("SELECT COUNT(*) FROM claims c JOIN transcript_chunks tc ON c.chunk_id = tc.id WHERE tc.transcription_id = %s", (transcription_id,))
        claims_count = cur.fetchone()[0]

    # Get guide info
    cur.execute("SELECT id, title, word_count FROM guides WHERE video_id = %s ORDER BY id DESC LIMIT 1", (video_id,))
    guide_row = cur.fetchone()

    # Get branch suggestions count
    branch_count = 0
    if guide_row:
        cur.execute("SELECT COUNT(*) FROM branch_suggestions WHERE guide_id = %s", (guide_row[0],))
        branch_count = cur.fetchone()[0]

    cur.close()
    conn.close()

    # Calculate progress
    status = video["status"]
    step_map = {
        "pending": 0, "downloading": 1, "downloaded": 2,
        "transcribing": 3, "transcribed": 5, "transcription_failed": 3,
        "completed": 10,
    }
    current_step = step_map.get(status, 0)
    progress = int((current_step / 10) * 100) if current_step > 0 else 0

    return json.dumps({
        "video_id": video_id,
        "title": video["title"],
        "source_url": video["source_url"],
        "status": status,
        "progress_percent": progress,
        "current_step": current_step,
        "total_steps": 10,
        "transcription_id": transcription_id,
        "transcription_word_count": trans_row[1] if trans_row else 0,
        "chunks_count": chunks_count,
        "claims_count": claims_count,
        "guide": {"id": guide_row[0], "title": guide_row[1], "word_count": guide_row[2]} if guide_row else None,
        "branch_suggestions_count": branch_count,
    }, indent=2, default=str)

def retry_failed_step(video_id, step=None):
    """Retry a failed pipeline step or resume from the last failure point."""
    status = json.loads(get_pipeline_status(video_id))
    if "error" in status:
        return json.dumps(status)

    current_status = status.get("status", "pending")
    if current_status == "completed":
        return json.dumps({"message": "Pipeline already completed. Use run_full_pipeline for a new run."})

    # Resume logic based on current status
    video = _get_video(video_id)
    file_path = None
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("SELECT file_path FROM videos WHERE id = %s", (video_id,))
    row = cur.fetchone()
    if row:
        file_path = row[0]
    cur.close()
    conn.close()

    if not file_path:
        return json.dumps({"error": "Cannot retry: no file path recorded. Re-download required."})

    if current_status in ("pending", "downloading", "downloaded"):
        return json.dumps({"message": "Re-running full pipeline from download", "result": json.loads(run_full_pipeline(video["source_url"]))})

    if current_status in ("transcribing", "transcription_failed"):
        _update_video(video_id, "transcribing")
        try:
            from cortex_tools.video_orchestrator import submit_transcription
            result = json.loads(submit_transcription(file_path))
            return json.dumps({"step": "transcribe", "status": "retried", "result": result})
        except Exception as e:
            _log_error("pipeline", f"Transcription retry failed for video {video_id}", "critical", {"video_id": video_id, "error": str(e)})
            _update_video(video_id, "transcription_failed", str(e))
            return json.dumps({"step": "transcribe", "status": "failed", "error": str(e)})

    return json.dumps({"error": f"Cannot retry from status: {current_status}"})

def cancel_pipeline(video_id):
    """Cancel a running pipeline by marking it as cancelled."""
    _update_video(video_id, "cancelled")
    _log_error("pipeline", f"Pipeline cancelled for video {video_id}", "info", {"video_id": video_id})
    return json.dumps({"video_id": video_id, "status": "cancelled"})

def list_pipelines(status=None, limit=20):
    """List all pipeline runs (videos) with their status."""
    conn = _get_db()
    cur = conn.cursor()
    if status:
        cur.execute("SELECT id, source_url, title, status, duration_seconds, created_at, error_message FROM videos WHERE status = %s ORDER BY created_at DESC LIMIT %s", (status, limit))
    else:
        cur.execute("SELECT id, source_url, title, status, duration_seconds, created_at, error_message FROM videos ORDER BY created_at DESC LIMIT %s", (limit,))
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

if __name__ == "__main__":
    print("Pipeline Orchestrator loaded")
