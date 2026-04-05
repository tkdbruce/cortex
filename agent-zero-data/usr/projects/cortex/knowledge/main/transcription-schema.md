# Transcription Schema

## Data Flow
```
YouTube URL → yt-dlp download → .mp4 file → Faster-Whisper → raw transcript text
→ clean_transcript() → chunk_text(max_words=500) → transcript_chunks table
→ Qdrant vector store (for semantic search)
```

## File Naming Convention
- YouTube: `/data/transcriptions/youtube/{video_title}_{video_id}.mp4`
- Reddit: `/data/transcriptions/reddit/{post_id}.mp4`
- Podcasts: `/data/transcriptions/podcasts/{episode_name}.mp4`
- Other: `/data/transcriptions/other_sources/{filename}.mp4`

## Database Schema
- `videos`: tracks source_url, status (pending→downloading→transcribing→transcribed→failed)
- `transcriptions`: stores full_text, word_count, language
- `transcript_chunks`: individual ~500-word segments with semantic_title and qdrant_point_id
- `claims`: extracted factual claims with fact_check_status

## Status Values
- `pending`: URL received, not yet processed
- `downloading`: yt-dlp in progress
- `transcribing`: submitted to Faster-Whisper
- `transcribed`: complete, ready for analysis
- `failed`: error occurred (check error_message column)
