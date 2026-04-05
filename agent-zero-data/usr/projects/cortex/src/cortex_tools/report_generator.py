"""Report Generator - User-friendly error, progress, and health reports."""
import json
import os
from datetime import datetime

def _get_db():
    from cortex_tools.database_manager import get_connection
    return get_connection()

def generate_error_report(hours=24):
    """
    Generate a human-readable error report for the last N hours.
    Designed for the "Cortex, show me recent errors" workflow.
    """
    from cortex_tools.database_manager import get_recent_errors
    errors = json.loads(get_recent_errors(hours=hours, limit=100))
    
    if not errors:
        return f"No errors reported in the last {hours} hours."
    
    by_severity = {}
    by_service = {}
    unresolved = []
    
    for err in errors:
        sev = err.get("severity", "unknown")
        svc = err.get("service_name", "unknown")
        by_severity[sev] = by_severity.get(sev, 0) + 1
        by_service[svc] = by_service.get(svc, 0) + 1
        if not err.get("resolved"):
            unresolved.append(err)
    
    report = f"Error Report (Last {hours} Hours)\n{'='*40}\n\n"
    report += f"Total: {len(errors)} errors\n"
    report += f"Unresolved: {len(unresolved)}\n\n"
    
    report += "By Severity:\n"
    for sev, count in sorted(by_severity.items()):
        icon = {"critical": "🔴", "error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(sev, "•")
        report += f"  {icon} {sev}: {count}\n"
    
    report += f"\nBy Service:\n"
    for svc, count in sorted(by_service.items(), key=lambda x: -x[1]):
        report += f"  • {svc}: {count}\n"
    
    if unresolved:
        report += f"\nUnresolved Issues:\n"
        for err in unresolved[:10]:
            report += f"  [{err.get('severity', '?')}] {err.get('service_name', '?')}: {err.get('error_message', '')[:80]}\n"
            report += f"    ID: {err.get('id')} | Time: {err.get('timestamp', '')}\n"
    
    report += f"\n{'='*40}\n"
    report += "Copy detailed JSON to Claude for technical diagnosis:\n"
    report += json.dumps(errors[:5], indent=2, default=str)[:1000]
    
    return report

def generate_video_report(video_id):
    """Generate a full analysis report for a specific video."""
    from cortex_tools.video_manager import get_video_with_guides
    from cortex_tools.claim_manager import get_claim_stats
    from cortex_tools.pipeline_orchestrator import get_pipeline_status
    
    video_data = json.loads(get_video_with_guides(video_id))
    if "error" in video_data:
        return json.dumps(video_data)
    
    pipeline = json.loads(get_pipeline_status(video_id))
    claims = json.loads(get_claim_stats(video_id=video_id))
    
    report = f"Video Report: {video_data['video'].get('title', 'Unknown')}\n{'='*50}\n\n"
    report += f"URL: {video_data['video'].get('source_url', '')}\n"
    report += f"Status: {video_data['video'].get('status', '')}\n"
    report += f"Pipeline Progress: {pipeline.get('progress_percent', 0)}% (Step {pipeline.get('current_step', 0)}/10)\n\n"
    
    report += f"Transcription: {pipeline.get('transcription_word_count', 0)} words\n"
    report += f"Chunks: {pipeline.get('chunks_count', 0)}\n\n"
    
    report += f"Claims Analysis:\n"
    report += f"  Total: {claims.get('total_claims', 0)}\n"
    report += f"  By Status: {claims.get('by_status', {})}\n"
    report += f"  By Type: {claims.get('by_type', {})}\n"
    report += f"  Avg Confidence: {claims.get('avg_confidence_score', 'N/A')}\n\n"
    
    guides = video_data.get("guides", [])
    report += f"Guides: {len(guides)}\n"
    for g in guides:
        report += f"  • {g.get('title', '')} ({g.get('word_count', 0)} words)\n"
    
    suggestions = video_data.get("branch_suggestions", [])
    if suggestions:
        report += f"\nBranch Suggestions ({len(suggestions)}):\n"
        for s in suggestions[:5]:
            report += f"  [{s.get('suggestion_type', '')}] {s.get('suggestion_text', '')[:80]}\n"
    
    return report

def generate_health_report():
    """Generate a human-readable health report of all services."""
    from cortex_tools.health_checker import run_health_sweep
    sweep = json.loads(run_health_sweep())
    
    report = f"Service Health Report\n{'='*30}\n"
    report += f"Timestamp: {datetime.fromtimestamp(sweep.get('timestamp', 0)).isoformat()}\n\n"
    
    all_healthy = True
    for name, info in sweep.get("services", {}).items():
        status = info.get("status", "unknown")
        icon = "✓" if status == "healthy" else "✗"
        if status != "healthy":
            all_healthy = False
        ms = info.get("response_time_ms", "N/A")
        error = info.get("error", "")
        report += f"  {icon} {name}: {status}"
        if ms != "N/A":
            report += f" ({ms}ms)"
        if error:
            report += f" - {error[:60]}"
        report += "\n"
    
    report += f"\nOverall: {'All services healthy' if all_healthy else 'Issues detected'}\n"
    
    if not all_healthy:
        report += "\nSuggested actions:\n"
        for name, info in sweep.get("services", {}).items():
            if info.get("status") != "healthy":
                report += f"  • docker restart cortex-{name}\n"
    
    return report

def generate_progress_report(video_id):
    """Generate a progress report for a running pipeline."""
    from cortex_tools.pipeline_orchestrator import get_pipeline_status
    status = json.loads(get_pipeline_status(video_id))
    if "error" in status:
        return json.dumps(status)
    
    step_names = {
        0: "Pending", 1: "Downloading", 2: "Downloaded",
        3: "Transcribing", 4: "Transcribing", 5: "Saving Transcription",
        6: "Chunking", 7: "Vectorizing", 8: "Fact-Checking",
        9: "Synthesizing Guide", 10: "Complete",
    }
    
    current = status.get("current_step", 0)
    step_name = step_names.get(current, "Unknown")
    progress = status.get("progress_percent", 0)
    
    report = f"Pipeline Progress: {progress}%\n"
    report += f"Video: {status.get('title', 'Unknown')}\n"
    report += f"Current Step: {current}/10 - {step_name}\n"
    report += f"Status: {status.get('status', 'unknown')}\n\n"
    
    report += "Details:\n"
    report += f"  Transcription: {status.get('transcription_word_count', 0)} words\n"
    report += f"  Chunks: {status.get('chunks_count', 0)}\n"
    report += f"  Claims: {status.get('claims_count', 0)}\n"
    
    guide = status.get("guide")
    if guide:
        report += f"  Guide: {guide.get('title', '')} ({guide.get('word_count', 0)} words)\n"
    
    return report

def export_for_claude(data):
    """Format any data for easy copy-paste to Claude for diagnosis."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            return data
    return json.dumps(data, indent=2, default=str)

if __name__ == "__main__":
    print("Report Generator loaded")
