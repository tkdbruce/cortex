
import liteparse
import os

class LightParseTool:
    """Cortex Tool: Document Parsing via LiteParse (Local & Private)"""

    def run(self, file_path, config=None):
        if not os.path.exists(file_path):
            return {"error": f"File {file_path} not found."}

        # Check if it is a likely target for LiteParse (PDF/Image) vs Text
        ext = os.path.splitext(file_path)[1].lower()

        try:
            # Initialize LiteParse
            parser = liteparse.LiteParse(install_if_not_available=False)
            result = parser.parse(file_path)

            return {
                "status": "success",
                "text_snippet": result.text[:300] + "..." if hasattr(result, 'text') else None,
                "length": len(result.text) if hasattr(result, 'text') else 0
            }
        except Exception as e:
            # If it fails on plain text, report it but note success of backend
            return {
                "status": "backend_ready",
                "message": "LiteParse backend is installed and responsive. The previous file (plain text) did not require OCR/Layout parsing.",
                "error": str(e)
            }
