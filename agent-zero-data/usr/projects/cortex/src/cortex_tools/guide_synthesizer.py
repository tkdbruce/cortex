"""Guide Synthesizer - LLM-powered guide generation from transcripts, claims, and analysis."""
import json
import os
import time

def _call_llm(messages, model=None, temperature=0.7):
    """Call OpenRouter LLM for guide synthesis."""
    from cortex_tools.utils import call_openrouter
    model = model or os.getenv("GUIDE_MODEL", "deepseek/deepseek-chat")
    return call_openrouter(messages, model=model, temperature=temperature)

def _get_db():
    from cortex_tools.database_manager import get_connection
    return get_connection()

def synthesize_guide(video_id, title=None, include_claims=True, include_transcript_summary=True):
    """
    Generate a comprehensive guide from a video's transcript and claims.

    Args:
        video_id: Video ID in the database
        title: Custom guide title (auto-generated if None)
        include_claims: Include fact-checked claims in the guide
        include_transcript_summary: Include transcript summary

    Returns:
        dict with guide_id, title, content, word_count
    """
    conn = _get_db()
    cur = conn.cursor()

    # Get video info
    cur.execute("SELECT id, source_url, title, description, duration_seconds FROM videos WHERE id = %s", (video_id,))
    video = cur.fetchone()
    if not video:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Video {video_id} not found"})
    video_data = dict(zip(["id", "source_url", "title", "description", "duration_seconds"], video))

    # Get transcription
    cur.execute("SELECT id, full_text, word_count, language FROM transcriptions WHERE video_id = %s ORDER BY id DESC LIMIT 1", (video_id,))
    trans_row = cur.fetchone()
    transcript_text = ""
    transcription_id = None
    if trans_row:
        transcription_id = trans_row[0]
        transcript_text = trans_row[1] or ""
        transcript_word_count = trans_row[2]

    # Get chunks for structured context
    chunks = []
    if transcription_id:
        cur.execute("SELECT chunk_index, text, semantic_title FROM transcript_chunks WHERE transcription_id = %s ORDER BY chunk_index", (transcription_id,))
        for row in cur.fetchall():
            chunks.append({"index": row[0], "text": row[1], "title": row[2]})

    # Get claims
    claims_data = []
    if include_claims and transcription_id:
        cur.execute("""
            SELECT c.id, c.claim_text, c.claim_type, c.confidence_score, 
                   c.fact_check_status, c.fact_check_result, c.sources
            FROM claims c
            JOIN transcript_chunks tc ON c.chunk_id = tc.id
            WHERE tc.transcription_id = %s
            ORDER BY c.confidence_score DESC
        """, (transcription_id,))
        for row in cur.fetchall():
            claims_data.append({
                "id": row[0],
                "claim_text": row[1],
                "claim_type": row[2],
                "confidence_score": row[3],
                "fact_check_status": row[4],
                "fact_check_result": row[5],
                "sources": row[6],
            })

    cur.close()
    conn.close()

    if not transcript_text:
        return json.dumps({"error": f"No transcription found for video {video_id}"})

    # Build LLM prompt
    system_prompt = """You are an expert research analyst and guide synthesizer. 
Your task is to create a comprehensive, well-structured guide from a video transcript and its fact-checked claims.

Rules:
- Write in clear, professional markdown
- Organize with headers, bullet points, and numbered lists
- Include key takeaways at the top
- Cite specific claims with their fact-check status
- Note any unverified or disputed claims
- Keep it concise but thorough
- Use tables where appropriate
- End with "Further Exploration" suggestions"""

    user_prompt = f"""Create a comprehensive guide from this video content.

Video: {video_data.get('title', 'Unknown')}
URL: {video_data.get('source_url', '')}
Duration: {video_data.get('duration_seconds', 0)}s
Language: {trans_row[2] if trans_row else 'en'}

"""
    if include_transcript_summary and chunks:
        user_prompt += f"\n## Transcript Structure ({len(chunks)} chunks)\n"
        for chunk in chunks[:20]:  # Limit to first 20 for context
            title = chunk.get("title", f"Part {chunk['index']+1}")
            preview = chunk["text"][:200] if chunk.get("text") else ""
            user_prompt += f"\n### {title}\n{preview}...\n"
    elif include_transcript_summary and transcript_text:
        user_prompt += f"\n## Full Transcript ({len(transcript_text.split())} words)\n"
        user_prompt += transcript_text[:4000] + "\n...(truncated)\n"

    if claims_data:
        user_prompt += f"\n## Fact-Checked Claims ({len(claims_data)} total)\n"
        for claim in claims_data[:15]:
            status = claim.get("fact_check_status", "pending")
            user_prompt += f"- [{status.upper()}] {claim['claim_text']}"
            if claim.get("fact_check_result"):
                user_prompt += f" → {claim['fact_check_result'][:100]}"
            if claim.get("sources"):
                sources = claim["sources"] if isinstance(claim["sources"], list) else [claim["sources"]]
                user_prompt += f" (Sources: {', '.join(str(s) for s in sources[:3])})"
            user_prompt += "\n"

    user_prompt += "\n\nGenerate the comprehensive guide now in markdown format."

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    response = _call_llm(messages)
    guide_content = response.get("choices", [{}])[0].get("message", {}).get("content", "")

    if not guide_content:
        return json.dumps({"error": "LLM returned empty guide content", "raw_response": response})

    guide_title = title or f"Guide: {video_data.get('title', 'Unknown')}"
    word_count = len(guide_content.split())

    # Save to database
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO guides (video_id, title, content, format, word_count) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (video_id, guide_title, guide_content, "markdown", word_count)
    )
    guide_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()

    return json.dumps({
        "guide_id": guide_id,
        "video_id": video_id,
        "title": guide_title,
        "word_count": word_count,
        "content_preview": guide_content[:300] + "...",
    }, default=str)

def save_guide(video_id, title, content, format="markdown"):
    """Save a guide to the database."""
    word_count = len(content.split())
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO guides (video_id, title, content, format, word_count) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (video_id, title, content, format, word_count)
    )
    guide_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"guide_id": guide_id, "title": title, "word_count": word_count}, default=str)

def get_guide(guide_id):
    """Retrieve a guide by ID."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, video_id, title, content, format, word_count, created_at FROM guides WHERE id = %s", (guide_id,))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Guide {guide_id} not found"})
    cols = [desc[0] for desc in cur.description]
    result = dict(zip(cols, row))
    cur.close()
    conn.close()
    return json.dumps(result, indent=2, default=str)

def list_guides(video_id=None, limit=20):
    """List guides, optionally filtered by video."""
    conn = _get_db()
    cur = conn.cursor()
    if video_id:
        cur.execute("SELECT id, video_id, title, format, word_count, created_at FROM guides WHERE video_id = %s ORDER BY created_at DESC LIMIT %s", (video_id, limit))
    else:
        cur.execute("SELECT id, video_id, title, format, word_count, created_at FROM guides ORDER BY created_at DESC LIMIT %s", (limit,))
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def generate_branch_options(guide_id):
    """
    Generate branching next-step options from a guide.
    Saves suggestions to branch_suggestions table.
    """
    guide_data = json.loads(get_guide(guide_id))
    if "error" in guide_data:
        return json.dumps(guide_data)

    content = guide_data.get("content", "")
    title = guide_data.get("title", "")

    messages = [
        {"role": "system", "content": """You are a research branching assistant. Given a guide, suggest 4 concrete next steps a user could pursue. Each suggestion should be specific, actionable, and tied to content in the guide.

Return JSON only:
[
  {"suggestion_text": "...", "suggestion_type": "deep_dive|related_topic|automation|social", "priority": 1-5, "metadata": {"reason": "..."}}
]"""},
        {"role": "user", "content": f"Guide: {title}\n\n{content[:3000]}..."},
    ]

    response = _call_llm(messages, temperature=0.8)
    raw = response.get("choices", [{}])[0].get("message", {}).get("content", "")

    # Parse suggestions and save
    try:
        suggestions = json.loads(raw)
    except json.JSONDecodeError:
        return json.dumps({"error": "Failed to parse LLM suggestions", "raw": raw[:500]})

    conn = _get_db()
    cur = conn.cursor()
    saved = []
    for s in suggestions:
        cur.execute(
            "INSERT INTO branch_suggestions (guide_id, suggestion_text, suggestion_type, priority, metadata) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (guide_id, s.get("suggestion_text", ""), s.get("suggestion_type", ""), s.get("priority", 0), json.dumps(s.get("metadata", {})))
        )
        saved.append({"id": cur.fetchone()[0], **s})
    conn.commit()
    cur.close()
    conn.close()

    return json.dumps({"guide_id": guide_id, "suggestions": saved}, indent=2, default=str)

def save_branch_suggestion(guide_id, text, suggestion_type, priority=0, metadata=None):
    """Manually save a branch suggestion."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO branch_suggestions (guide_id, suggestion_text, suggestion_type, priority, metadata) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (guide_id, text, suggestion_type, priority, json.dumps(metadata or {}))
    )
    suggestion_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"suggestion_id": suggestion_id}, default=str)

if __name__ == "__main__":
    print("Guide Synthesizer loaded")
