-- Cortex Database Initialization Script

-- Core Tables

CREATE TABLE IF NOT EXISTS videos (
    id SERIAL PRIMARY KEY,
    source_type VARCHAR(50),
    source_url TEXT UNIQUE,
    title TEXT,
    channel_or_author VARCHAR(255),
    duration_seconds INT,
    language_detected VARCHAR(10),
    downloaded_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(50),
    file_path TEXT,
    metadata JSONB
);

CREATE TABLE IF NOT EXISTS transcriptions (
    id SERIAL PRIMARY KEY,
    video_id INT REFERENCES videos(id),
    content TEXT,
    content_word_count INT,
    language VARCHAR(10),
    translated BOOLEAN DEFAULT FALSE,
    original_language VARCHAR(10),
    transcription_model VARCHAR(100),
    chunks_count INT,
    created_at TIMESTAMP DEFAULT NOW(),
    cleaned_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS transcript_chunks (
    id SERIAL PRIMARY KEY,
    transcription_id INT REFERENCES transcriptions(id),
    chunk_number INT,
    part_label VARCHAR(255),
    content TEXT,
    word_count INT,
    vector_stored BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS claims (
    id SERIAL PRIMARY KEY,
    transcript_chunk_id INT REFERENCES transcript_chunks(id),
    claim_text TEXT,
    confidence_score FLOAT,
    fact_check_status VARCHAR(50),
    credibility_score FLOAT,
    fact_check_sources JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS guides (
    id SERIAL PRIMARY KEY,
    primary_video_id INT REFERENCES videos(id),
    title TEXT,
    content TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS branch_suggestions (
    id SERIAL PRIMARY KEY,
    guide_id INT REFERENCES guides(id),
    option_number INT,
    title VARCHAR(255),
    description TEXT,
    reasoning TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cortex_errors (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT NOW(),
    service_name VARCHAR(100),
    error_code VARCHAR(50),
    error_message TEXT,
    stack_trace TEXT,
    severity VARCHAR(20),
    context_data JSONB,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS service_health (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(100),
    port INT,
    status VARCHAR(50),
    response_time_ms INT,
    checked_at TIMESTAMP DEFAULT NOW()
);