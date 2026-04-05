-- Cortex Database Initialization
CREATE TABLE IF NOT EXISTS videos (
    id SERIAL PRIMARY KEY,
    source_url TEXT NOT NULL,
    source_type VARCHAR(50) DEFAULT 'youtube',
    title TEXT,
    description TEXT,
    duration_seconds INTEGER,
    status VARCHAR(50) DEFAULT 'pending',
    file_path TEXT,
    transcript_path TEXT,
    language VARCHAR(10) DEFAULT 'en',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    error_message TEXT
);
CREATE TABLE IF NOT EXISTS transcriptions (
    id SERIAL PRIMARY KEY,
    video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
    full_text TEXT,
    language VARCHAR(10),
    duration_seconds FLOAT,
    word_count INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS transcript_chunks (
    id SERIAL PRIMARY KEY,
    transcription_id INTEGER REFERENCES transcriptions(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    word_count INTEGER,
    semantic_title TEXT,
    qdrant_point_id UUID,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS claims (
    id SERIAL PRIMARY KEY,
    chunk_id INTEGER REFERENCES transcript_chunks(id) ON DELETE CASCADE,
    claim_text TEXT NOT NULL,
    claim_type VARCHAR(50) DEFAULT 'factual',
    confidence_score FLOAT,
    fact_check_status VARCHAR(50) DEFAULT 'pending',
    fact_check_result TEXT,
    sources TEXT[],
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS guides (
    id SERIAL PRIMARY KEY,
    video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    format VARCHAR(50) DEFAULT 'markdown',
    word_count INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS branch_suggestions (
    id SERIAL PRIMARY KEY,
    guide_id INTEGER REFERENCES guides(id) ON DELETE CASCADE,
    suggestion_text TEXT NOT NULL,
    suggestion_type VARCHAR(50),
    priority INTEGER DEFAULT 0,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS cortex_errors (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(100) NOT NULL,
    error_message TEXT NOT NULL,
    severity VARCHAR(20) DEFAULT 'error',
    error_code VARCHAR(50),
    context_data JSONB DEFAULT '{}',
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP,
    timestamp TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS service_health (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL,
    response_time_ms FLOAT,
    details JSONB DEFAULT '{}',
    checked_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status);
CREATE INDEX IF NOT EXISTS idx_transcriptions_video_id ON transcriptions(video_id);
CREATE INDEX IF NOT EXISTS idx_chunks_transcription_id ON transcript_chunks(transcription_id);
CREATE INDEX IF NOT EXISTS idx_claims_fact_check_status ON claims(fact_check_status);
CREATE INDEX IF NOT EXISTS idx_errors_severity ON cortex_errors(severity);
CREATE INDEX IF NOT EXISTS idx_errors_timestamp ON cortex_errors(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_errors_service ON cortex_errors(service_name);
CREATE INDEX IF NOT EXISTS idx_service_health_service ON service_health(service_name);
