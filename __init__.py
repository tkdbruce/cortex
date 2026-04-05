"""
Cortex Tools Library
====================
Python tools that Cortex agent calls via Agent Zero's code_execution_tool.

Each tool handles a specific domain:
- health_checker: Validates all backend services
- video_orchestrator: Orchestrates full video → guide pipeline
- transcription_manager: Manages video file lifecycle + transcription
- fact_checker: Extracts claims and fact-checks them
- vector_store: Queries Qdrant for semantic search
- database_manager: Direct PostgreSQL queries
- error_logger: Centralized error tracking
- utils: Shared utilities (LLM calls, text cleaning, etc.)

Usage in Cortex:
    from cortex_tools import health_checker, video_orchestrator
    result = health_checker.run_health_sweep()
"""

__version__ = "1.0.0"
__author__ = "Cortex Orchestration Framework"

import os
import json
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
_env_path = Path(__file__).parent.parent / ".a0proj" / "variables.env"
if _env_path.exists():
    load_dotenv(_env_path)

_secrets_path = Path(__file__).parent.parent / ".a0proj" / "secrets.env"
if _secrets_path.exists():
    load_dotenv(_secrets_path)

# ============================================================================
# Configuration
# ============================================================================

class CortexConfig:
    """Central configuration for all Cortex tools."""
    
    # Backend Services
    POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_USER = os.getenv("POSTGRES_USER", "cortex_user")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "cortex_secure_2025")
    POSTGRES_DB = os.getenv("POSTGRES_DB", "cortex")
    
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "redis_secure_2025")
    
    QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
    QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")
    
    FASTER_WHISPER_URL = os.getenv("FASTER_WHISPER_URL", "http://localhost:8001")
    CRAWL4AI_URL = os.getenv("CRAWL4AI_URL", "http://localhost:8002")
    FASTAPI_GATEWAY_URL = os.getenv("FASTAPI_GATEWAY_URL", "http://localhost:8000")
    
    # LLM Configuration
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1/chat/completions")
    LLM_MODEL = os.getenv("LLM_MODEL", "deepseek/deepseek-chat")  # or "meta-llama/llama-3.1-70b-instruct:free"
    
    # Transcription Settings
    TRANSCRIPTION_CHUNK_SIZE_WORDS = int(os.getenv("TRANSCRIPTION_CHUNK_SIZE_WORDS", "500"))
    TRANSCRIPTION_TIMEOUT_SECONDS = int(os.getenv("TRANSCRIPTION_TIMEOUT_SECONDS", "1800"))  # 30 min
    TRANSCRIPTION_POLL_INTERVAL = 5  # Check every 5 seconds
    
    # Directories
    TRANSCRIPTIONS_BASE_DIR = os.getenv("TRANSCRIPTIONS_BASE_DIR", "/transcriptions")
    PROJECTS_BASE_DIR = os.getenv("PROJECTS_BASE_DIR", "/a0/usr/projects/cortex")
    
    # Retry Settings
    MAX_RETRIES = 3
    RETRY_BACKOFF_FACTOR = 2  # Exponential backoff: 1s, 2s, 4s, etc.
    
    @classmethod
    def to_dict(cls):
        """Return all config as dictionary (safe for logging, no secrets)."""
        return {
            "postgres_host": cls.POSTGRES_HOST,
            "postgres_port": cls.POSTGRES_PORT,
            "redis_host": cls.REDIS_HOST,
            "qdrant_host": cls.QDRANT_HOST,
            "faster_whisper_url": cls.FASTER_WHISPER_URL,
            "crawl4ai_url": cls.CRAWL4AI_URL,
            "llm_model": cls.LLM_MODEL,
        }


# ============================================================================
# Shared Exceptions
# ============================================================================

class CortexError(Exception):
    """Base exception for all Cortex errors."""
    pass


class ServiceUnhealthyError(CortexError):
    """Raised when a backend service is unavailable."""
    pass


class TranscriptionTimeoutError(CortexError):
    """Raised when transcription exceeds timeout."""
    pass


class DatabaseError(CortexError):
    """Raised for database operation failures."""
    pass


class LLMError(CortexError):
    """Raised for LLM API failures."""
    pass


# ============================================================================
# Response Format Standard
# ============================================================================

def format_response(success: bool, data=None, error=None, error_code=None, meta=None):
    """
    Standard response format for all Cortex tools.
    
    Args:
        success (bool): Whether operation succeeded
        data (dict): Result data if successful
        error (str): Error message if failed
        error_code (str): Error code for categorization
        meta (dict): Metadata (timestamps, durations, etc.)
    
    Returns:
        dict: Standardized response
    
    Example:
        return format_response(
            success=True,
            data={"transcription_id": 123, "word_count": 5000},
            meta={"duration_seconds": 45.2}
        )
    """
    response = {
        "success": success,
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }
    
    if data:
        response["data"] = data
    
    if error:
        response["error"] = error
    
    if error_code:
        response["error_code"] = error_code
    
    if meta:
        response["meta"] = meta
    
    return response


# ============================================================================
# Import all tools (lazy load to avoid circular imports)
# ============================================================================

def get_all_tools():
    """Returns list of all available Cortex tools."""
    return [
        "health_checker",
        "video_orchestrator",
        "transcription_manager",
        "fact_checker",
        "vector_store",
        "database_manager",
        "error_logger",
        "utils",
    ]


__all__ = [
    "CortexConfig",
    "CortexError",
    "ServiceUnhealthyError",
    "TranscriptionTimeoutError",
    "DatabaseError",
    "LLMError",
    "format_response",
    "get_all_tools",
]
