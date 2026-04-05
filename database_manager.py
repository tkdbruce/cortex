"""
Database Manager Tool
=====================
Direct PostgreSQL queries for Cortex operations.
Handles metadata tracking, error logging, and reporting.

Usage:
    result = query_videos(status="transcribed")
    result = log_video_status(video_id=123, status="transcribing")
    result = get_recent_errors(hours=24)
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta
import json
from typing import Dict, List, Optional
from . import CortexConfig, format_response, DatabaseError

# ============================================================================
# Database Connection
# ============================================================================

def _get_connection():
    """Get PostgreSQL connection."""
    try:
        conn = psycopg2.connect(
            host=CortexConfig.POSTGRES_HOST,
            port=CortexConfig.POSTGRES_PORT,
            user=CortexConfig.POSTGRES_USER,
            password=CortexConfig.POSTGRES_PASSWORD,
            database=CortexConfig.POSTGRES_DB,
        )
        return conn
    except psycopg2.Error as e:
        raise DatabaseError(f"PostgreSQL connection failed: {e}")


# ============================================================================
# Video Metadata Operations
# ============================================================================

def register_video(source_type: str, source_url: str, title: str = None, **kwargs):
    """
    Register a new video in the database.
    
    Args:
        source_type: 'youtube', 'reddit', 'podcast', etc.
        source_url: Full URL to the source
        title: Video/content title (optional)
        **kwargs: Additional metadata (channel, duration, etc.)
    
    Returns:
        dict: {video_id, status, metadata}
    """
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        metadata = kwargs.get("metadata", {})
        
        cur.execute("""
            INSERT INTO videos (source_type, source_url, title, status, metadata)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, source_type, source_url, status, created_at
        """, (
            source_type,
            source_url,
            title,
            "downloading",
            json.dumps(metadata),
        ))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "video_id": result["id"],
                "source_type": result["source_type"],
                "status": result["status"],
                "created_at": result["created_at"].isoformat() if result["created_at"] else None,
            }
        )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


def update_video_status(video_id: int, status: str, metadata_update: Dict = None):
    """
    Update video status.
    
    Args:
        video_id: Video ID
        status: New status (downloading, queued_for_transcription, transcribing, transcribed, cleaned_up)
        metadata_update: Dict to merge into existing metadata
    
    Returns:
        dict: Updated video record
    """
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Get current metadata
        cur.execute("SELECT metadata FROM videos WHERE id = %s", (video_id,))
        row = cur.fetchone()
        
        if not row:
            return format_response(success=False, error="Video not found", error_code="NOT_FOUND")
        
        # Merge metadata
        current_metadata = row["metadata"] or {}
        if metadata_update:
            current_metadata.update(metadata_update)
        
        # Update
        cur.execute("""
            UPDATE videos
            SET status = %s, metadata = %s, updated_at = NOW()
            WHERE id = %s
            RETURNING id, status, updated_at
        """, (status, json.dumps(current_metadata), video_id))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "video_id": result["id"],
                "status": result["status"],
                "updated_at": result["updated_at"].isoformat(),
            }
        )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


def query_videos(status: str = None, source_type: str = None, limit: int = 10):
    """Query videos by status or source type."""
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        where_clauses = []
        params = []
        
        if status:
            where_clauses.append("status = %s")
            params.append(status)
        
        if source_type:
            where_clauses.append("source_type = %s")
            params.append(source_type)
        
        where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        cur.execute(f"""
            SELECT id, source_type, source_url, title, status, created_at
            FROM videos
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT %s
        """, params + [limit])
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "count": len(rows),
                "videos": [dict(r) for r in rows]
            }
        )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


# ============================================================================
# Error Logging
# ============================================================================

def log_error(service_name: str, error_message: str, severity: str = "error",
              stack_trace: str = None, context_data: Dict = None, error_code: str = None):
    """
    Log error to centralized error table.
    
    Args:
        service_name: Name of service that errored
        error_message: Human-readable error message
        severity: 'debug', 'info', 'warning', 'error', 'critical'
        stack_trace: Full stack trace if available
        context_data: Dict with context (video_id, claim_id, etc.)
        error_code: Error code for categorization
    
    Returns:
        dict: {error_id, logged_at}
    """
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        cur.execute("""
            INSERT INTO cortex_errors (service_name, error_message, severity, stack_trace, context_data, error_code)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, timestamp
        """, (
            service_name,
            error_message,
            severity,
            stack_trace,
            json.dumps(context_data or {}),
            error_code,
        ))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "error_id": result["id"],
                "logged_at": result["timestamp"].isoformat(),
            }
        )
    
    except psycopg2.Error as e:
        print(f"[Critical] Could not log error to database: {e}")
        return format_response(
            success=False,
            error=f"Could not log error: {e}",
            error_code="DB_ERROR"
        )


def get_recent_errors(hours: int = 24, service_name: str = None, severity: str = None, limit: int = 20):
    """
    Retrieve recent errors for diagnosis.
    
    Args:
        hours: Get errors from last N hours
        service_name: Filter by service (optional)
        severity: Filter by severity level (optional)
        limit: Max results
    
    Returns:
        dict: List of recent errors
    """
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        where_clauses = ["timestamp > NOW() - INTERVAL '%s hours'" % hours]
        params = []
        
        if service_name:
            where_clauses.append("service_name = %s")
            params.append(service_name)
        
        if severity:
            where_clauses.append("severity = %s")
            params.append(severity)
        
        where_clause = " AND ".join(where_clauses)
        
        cur.execute(f"""
            SELECT id, timestamp, service_name, error_message, severity, error_code, resolved
            FROM cortex_errors
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT %s
        """, params + [limit])
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "count": len(rows),
                "errors": [dict(r) for r in rows],
                "time_range_hours": hours,
            }
        )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


# ============================================================================
# Service Health Logging
# ============================================================================

def log_health_check(services_status: Dict, overall_status: str):
    """Log health check results to database."""
    try:
        conn = _get_connection()
        cur = conn.cursor()
        
        for service_name, status_data in services_status.items():
            cur.execute("""
                INSERT INTO service_health (service_name, status, response_time_ms, error_message)
                VALUES (%s, %s, %s, %s)
            """, (
                service_name,
                status_data.get("status"),
                status_data.get("response_time_ms"),
                status_data.get("error"),
            ))
        
        conn.commit()
        cur.close()
        conn.close()
    except psycopg2.Error as e:
        print(f"[Warning] Could not log health check: {e}")


# ============================================================================
# Transcription Metadata
# ============================================================================

def register_transcription(video_id: int, content: str, word_count: int,
                          language: str, model: str):
    """Register a transcription."""
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        cur.execute("""
            INSERT INTO transcriptions (video_id, content, content_word_count, language, transcription_model)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, created_at
        """, (video_id, content, word_count, language, model))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        return format_response(
            success=True,
            data={
                "transcription_id": result["id"],
                "word_count": word_count,
                "created_at": result["created_at"].isoformat(),
            }
        )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


# ============================================================================
# Direct Query Interface
# ============================================================================

def execute_query(sql: str, params: tuple = None):
    """
    Execute arbitrary SQL query (use with caution).
    For Cortex debugging and admin operations.
    """
    try:
        conn = _get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        cur.execute(sql, params or ())
        
        if sql.strip().upper().startswith("SELECT"):
            rows = cur.fetchall()
            cur.close()
            conn.close()
            return format_response(
                success=True,
                data={"rows": [dict(r) for r in rows]}
            )
        else:
            conn.commit()
            cur.close()
            conn.close()
            return format_response(
                success=True,
                data={"rows_affected": cur.rowcount}
            )
    
    except psycopg2.Error as e:
        return format_response(
            success=False,
            error=f"Database error: {e}",
            error_code="DB_ERROR"
        )


if __name__ == "__main__":
    # Test database connection
    try:
        conn = _get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM videos")
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        print(f"✓ Database connected. {count} videos registered.")
    except Exception as e:
        print(f"✗ Database error: {e}")
