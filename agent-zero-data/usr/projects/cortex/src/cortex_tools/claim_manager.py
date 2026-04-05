"""Claim Manager - Claims table CRUD and fact-check persistence."""
import json
import os

def _get_db():
    from cortex_tools.database_manager import get_connection
    return get_connection()

def save_claim(chunk_id, claim_text, claim_type="factual", confidence_score=None, fact_check_status="pending"):
    """Save a single extracted claim to the database."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO claims (chunk_id, claim_text, claim_type, confidence_score, fact_check_status) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (chunk_id, claim_text, claim_type, confidence_score, fact_check_status)
    )
    claim_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"claim_id": claim_id, "chunk_id": chunk_id, "claim_text": claim_text}, default=str)

def save_claims_batch(claims):
    """
    Save multiple claims at once.
    
    Args:
        claims: list of dicts with keys: chunk_id, claim_text, claim_type (optional),
                confidence_score (optional), fact_check_status (optional)
    
    Returns:
        dict with count and claim_ids
    """
    conn = _get_db()
    cur = conn.cursor()
    claim_ids = []
    for claim in claims:
        cur.execute(
            "INSERT INTO claims (chunk_id, claim_text, claim_type, confidence_score, fact_check_status) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (
                claim["chunk_id"],
                claim["claim_text"],
                claim.get("claim_type", "factual"),
                claim.get("confidence_score"),
                claim.get("fact_check_status", "pending"),
            )
        )
        claim_ids.append(cur.fetchone()[0])
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"saved": len(claim_ids), "claim_ids": claim_ids}, default=str)

def get_claims(chunk_id=None, video_id=None, fact_check_status=None, limit=50):
    """
    Query claims with optional filters.
    
    Args:
        chunk_id: Filter by specific chunk
        video_id: Filter by video (joins through transcript_chunks -> transcriptions)
        fact_check_status: Filter by status (pending/verified/disputed/unverifiable)
        limit: Max results
    
    Returns:
        list of claim records
    """
    conn = _get_db()
    cur = conn.cursor()
    
    base_query = """
        SELECT c.id, c.chunk_id, c.claim_text, c.claim_type, c.confidence_score,
               c.fact_check_status, c.fact_check_result, c.sources, c.created_at,
               tc.transcription_id, t.video_id
        FROM claims c
        JOIN transcript_chunks tc ON c.chunk_id = tc.id
        JOIN transcriptions t ON tc.transcription_id = t.id
        WHERE 1=1
    """
    params = []
    
    if chunk_id:
        base_query += " AND c.chunk_id = %s"
        params.append(chunk_id)
    if video_id:
        base_query += " AND t.video_id = %s"
        params.append(video_id)
    if fact_check_status:
        base_query += " AND c.fact_check_status = %s"
        params.append(fact_check_status)
    
    base_query += " ORDER BY c.created_at DESC LIMIT %s"
    params.append(limit)
    
    cur.execute(base_query, params)
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description]
    results = [dict(zip(cols, row)) for row in rows]
    cur.close()
    conn.close()
    return json.dumps(results, indent=2, default=str)

def update_fact_check_status(claim_id, status, fact_check_result=None, sources=None):
    """
    Update the fact-check status of a claim after verification.
    
    Args:
        claim_id: Claim ID
        status: "verified", "disputed", "unverifiable", "pending"
        fact_check_result: Text description of verification result
        sources: List of source URLs or references
    """
    conn = _get_db()
    cur = conn.cursor()
    sources_arr = "{" + ",".join(sources) + "}" if sources else None
    cur.execute(
        "UPDATE claims SET fact_check_status = %s, fact_check_result = %s, sources = %s WHERE id = %s",
        (status, fact_check_result, sources_arr, claim_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"claim_id": claim_id, "fact_check_status": status}, default=str)

def get_pending_fact_checks(limit=20):
    """Get all claims that haven't been fact-checked yet."""
    return get_claims(fact_check_status="pending", limit=limit)

def get_claims_by_status(status, limit=50):
    """Get claims filtered by their fact-check status."""
    return get_claims(fact_check_status=status, limit=limit)

def get_claim_sources(claim_id):
    """Get the verification sources for a specific claim."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, claim_text, fact_check_status, fact_check_result, sources FROM claims WHERE id = %s", (claim_id,))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return json.dumps({"error": f"Claim {claim_id} not found"})
    result = {
        "claim_id": row[0],
        "claim_text": row[1],
        "fact_check_status": row[2],
        "fact_check_result": row[3],
        "sources": row[4] or [],
    }
    cur.close()
    conn.close()
    return json.dumps(result, indent=2, default=str)

def get_claim_stats(video_id=None):
    """Get statistics about claims (counts by status, type, etc.)."""
    conn = _get_db()
    cur = conn.cursor()
    
    base_from = "FROM claims c JOIN transcript_chunks tc ON c.chunk_id = tc.id JOIN transcriptions t ON tc.transcription_id = t.id"
    where = "WHERE 1=1"
    params = []
    
    if video_id:
        where += " AND t.video_id = %s"
        params.append(video_id)
    
    # Total count
    cur.execute(f"SELECT COUNT(*) {base_from} {where}", params)
    total = cur.fetchone()[0]
    
    # By status
    cur.execute(f"SELECT fact_check_status, COUNT(*) {base_from} {where} GROUP BY fact_check_status", params)
    by_status = {row[0]: row[1] for row in cur.fetchall()}
    
    # By type
    cur.execute(f"SELECT claim_type, COUNT(*) {base_from} {where} GROUP BY claim_type", params)
    by_type = {row[0]: row[1] for row in cur.fetchall()}
    
    # Average confidence
    cur.execute(f"SELECT AVG(confidence_score) {base_from} {where}", params)
    avg_confidence = cur.fetchone()[0]
    
    cur.close()
    conn.close()
    
    return json.dumps({
        "total_claims": total,
        "by_status": by_status,
        "by_type": by_type,
        "avg_confidence_score": round(avg_confidence, 3) if avg_confidence else None,
    }, indent=2, default=str)

def delete_claim(claim_id):
    """Delete a claim by ID."""
    conn = _get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM claims WHERE id = %s", (claim_id,))
    deleted = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    return json.dumps({"deleted": deleted, "claim_id": claim_id})

if __name__ == "__main__":
    print("Claim Manager loaded")
