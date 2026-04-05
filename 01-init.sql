-- Cortex PostgreSQL Schema
-- Initialize on first container start

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";

-- Videos table: Track all ingested videos
CREATE TABLE IF NOT EXISTS videos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  url VARCHAR UNIQUE NOT NULL,
  title VARCHAR,
  channel VARCHAR,
  duration_seconds INT,
  file_path VARCHAR,
  status VARCHAR DEFAULT 'downloading',
  -- Status values: downloading, queued_for_transcription, transcribing, transcribed, cleaned_up
  downloaded_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  created_at TIMESTAMP DEFAULT NOW()
);

-- Transcriptions table: Store full transcripts
CREATE TABLE IF NOT EXISTS transcriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  language VARCHAR DEFAULT 'en',
  translated BOOLEAN DEFAULT false,
  language_model_used VARCHAR,  -- 'faster-whisper-large-v3', 'gemini', etc.
  chunks_count INT,
  created_at TIMESTAMP DEFAULT NOW(),
  CONSTRAINT unique_video_transcription UNIQUE (video_id)
);

-- Transcript chunks: For videos > 500 words, split into semantic parts
CREATE TABLE IF NOT EXISTS transcript_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transcription_id UUID NOT NULL REFERENCES transcriptions(id) ON DELETE CASCADE,
  chunk_number INT,
  part_label VARCHAR,  -- "Part 1 of 3: Introduction", "Part 2 of 3: Technical Details", etc.
  content TEXT NOT NULL,
  word_count INT,
  vector_stored BOOLEAN DEFAULT false,
  vector_id VARCHAR,  -- Reference to Qdrant vector ID
  created_at TIMESTAMP DEFAULT NOW()
);

-- Claims: Extracted claims from transcripts for fact-checking
CREATE TABLE IF NOT EXISTS claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transcript_chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
  claim_text TEXT NOT NULL,
  claim_type VARCHAR,  -- 'factual', 'statistical', 'opinion', 'advice'
  fact_check_status VARCHAR,  -- 'verified', 'disputed', 'unverified', 'pending'
  credibility_score INT,  -- 0-100
  sources JSONB,  -- [{ "source": "Wikipedia", "url": "...", "confidence": 0.95 }]
  notes TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

-- Guides: Generated comprehensive guides
CREATE TABLE IF NOT EXISTS guides (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  primary_video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  title VARCHAR,
  content TEXT,  -- Markdown content
  summary TEXT,  -- Brief summary for quick reference
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

-- Branch suggestions: Options for user to explore next
CREATE TABLE IF NOT EXISTS branch_suggestions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  guide_id UUID NOT NULL REFERENCES guides(id) ON DELETE CASCADE,
  option_number INT,
  title VARCHAR,
  description TEXT,
  reasoning TEXT,  -- Why this option was suggested
  created_at TIMESTAMP DEFAULT NOW()
);

-- Cortex errors: Centralized error logging from all services
CREATE TABLE IF NOT EXISTS cortex_errors (
  id SERIAL PRIMARY KEY,
  service VARCHAR NOT NULL,  -- 'crawl4ai', 'faster-whisper', 'postgres', 'redis', 'qdrant', 'celery', 'cortex-api'
  error_message TEXT,
  stack_trace TEXT,
  severity VARCHAR,  -- 'info', 'warning', 'error', 'critical'
  context JSONB,  -- Additional context (video_id, task_id, etc.)
  resolved BOOLEAN DEFAULT false,
  resolved_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW(),
  INDEX idx_service_created (service, created_at),
  INDEX idx_severity_created (severity, created_at)
);

-- Video-research index: For pattern recognition and querying
CREATE TABLE IF NOT EXISTS research_patterns (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pattern_name VARCHAR,
  pattern_type VARCHAR,  -- 'topic_cluster', 'claim_category', 'credibility_trend'
  videos JSONB,  -- [{ "video_id": "...", "relevance": 0.95 }, ...]
  created_at TIMESTAMP DEFAULT NOW(),
  INDEX idx_pattern_type (pattern_type)
);

-- Service health log: Track service uptime and health status
CREATE TABLE IF NOT EXISTS service_health (
  id SERIAL PRIMARY KEY,
  service VARCHAR NOT NULL,
  status VARCHAR,  -- 'healthy', 'degraded', 'offline'
  response_time_ms INT,
  error_message TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  INDEX idx_service_status_created (service, status, created_at)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status);
CREATE INDEX IF NOT EXISTS idx_videos_url ON videos(url);
CREATE INDEX IF NOT EXISTS idx_transcriptions_video_id ON transcriptions(video_id);
CREATE INDEX IF NOT EXISTS idx_transcript_chunks_transcription_id ON transcript_chunks(transcription_id);
CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(fact_check_status);
CREATE INDEX IF NOT EXISTS idx_guides_video_id ON guides(primary_video_id);
CREATE INDEX IF NOT EXISTS idx_cortex_errors_service ON cortex_errors(service);
CREATE INDEX IF NOT EXISTS idx_cortex_errors_severity ON cortex_errors(severity);
CREATE INDEX IF NOT EXISTS idx_cortex_errors_created_at ON cortex_errors(created_at);

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO cortex_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO cortex_user;
GRANT ALL PRIVILEGES ON SCHEMA public TO cortex_user;

-- Set default for timestamps
ALTER TABLE videos ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE claims ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE guides ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;
