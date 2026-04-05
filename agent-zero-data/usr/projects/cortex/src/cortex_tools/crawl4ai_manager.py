"""Crawl4AI Manager - Web scraping and content extraction via Crawl4AI Docker service."""
import requests
import os
import json

CRAWL4AI_HOST = os.getenv("CRAWL4AI_HOST", "localhost")
CRAWL4AI_PORT = os.getenv("CRAWL4AI_PORT", "11235")
BASE_URL = f"http://{CRAWL4AI_HOST}:{CRAWL4AI_PORT}"

def _post(endpoint, payload, timeout=120):
    """Internal helper for POST requests to Crawl4AI API."""
    url = f"{BASE_URL}{endpoint}"
    r = requests.post(url, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()

def _get(endpoint, timeout=30):
    """Internal helper for GET requests to Crawl4AI API."""
    url = f"{BASE_URL}{endpoint}"
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.json()

def crawl(urls, markdown=True, fit_mode=False, js_code=None, wait_for=None,
          selector=None, exclude_selector=None, screenshot=False,
          max_depth=0, external_links=False, social_links=False,
          cache=True, verbose=False):
    """
    Crawl one or more URLs and return structured content.

    Args:
        urls: Single URL string or list of URLs
        markdown: Return markdown content (default True)
        fit_mode: Use pruning content filter for cleaner output
        js_code: JavaScript string or list of strings to execute after page load
        wait_for: CSS selector to wait for before extracting content
        selector: CSS selector to extract specific content
        exclude_selector: CSS selector to exclude from extraction
        screenshot: Include base64 screenshot in results
        max_depth: Crawl depth (0 = single page only)
        external_links: Include external links in results
        social_links: Include social media links
        cache: Use cached results if available
        verbose: Include full HTML and metadata in response

    Returns:
        dict with crawl results per URL
    """
    if isinstance(urls, str):
        urls = [urls]

    body = {"urls": urls, "cache": cache}

    crawler_config = {}
    if max_depth > 0:
        crawler_config["max_depth"] = max_depth
    if external_links:
        crawler_config["external_links"] = external_links
    if social_links:
        crawler_config["social_links"] = social_links
    if js_code:
        if isinstance(js_code, str):
            js_code = [js_code]
        crawler_config["js_code"] = js_code
    if wait_for:
        crawler_config["wait_for"] = wait_for
    if screenshot:
        crawler_config["screenshot"] = True
    if crawler_config:
        body["crawler_config"] = crawler_config

    run_config = {}
    if markdown:
        md_config = {"filter": "fit_markdown"} if fit_mode else {}
        if selector:
            md_config["css_selector"] = selector
        if exclude_selector:
            md_config["excluded_tags"] = exclude_selector if isinstance(exclude_selector, list) else [exclude_selector]
        if md_config:
            run_config["markdown"] = md_config
    if run_config:
        body["run_config"] = run_config

    result = _post("/crawl", body, timeout=300)
    return result

def crawl_stream(urls, **kwargs):
    """
    Crawl URLs with streaming response (NDJSON).
    Yields results as each URL completes.

    Use for large batches to get incremental results.
    """
    if isinstance(urls, str):
        urls = [urls]

    body = {"urls": urls}
    if kwargs:
        body.update(kwargs)

    url = f"{BASE_URL}/crawl/stream"
    r = requests.post(url, json=body, stream=True, timeout=300)
    r.raise_for_status()

    results = []
    for line in r.iter_lines():
        if line:
            results.append(json.loads(line.decode("utf-8")))
    return results

def get_markdown(url, mode="raw", query=None):
    """
    Get markdown from a URL with optional content filtering.

    Args:
        url: URL to crawl
        mode: "raw", "fit" (pruned), "bm25" (search query), or "llm"
        query: Search query for bm25 mode, or prompt for llm mode

    Returns:
        dict with markdown content
    """
    body = {"url": url, "mode": mode}
    if query:
        body["query"] = query
    return _post("/md", body, timeout=120)

def screenshot(url, output_path=None):
    """
    Capture a full-page screenshot of a URL.

    Args:
        url: URL to screenshot
        output_path: Local file path to save (optional, returns base64 if None)

    Returns:
        Base64-encoded PNG string or saves to file
    """
    body = {"url": url}
    if output_path:
        body["output_path"] = output_path
    return _post("/screenshot", body, timeout=60)

def get_pdf(url, output_path=None):
    """
    Generate a PDF of a URL.

    Args:
        url: URL to convert
        output_path: Local file path to save (optional)

    Returns:
        Base64-encoded PDF or saves to file
    """
    body = {"url": url}
    if output_path:
        body["output_path"] = output_path
    return _post("/pdf", body, timeout=60)

def execute_js(url, scripts):
    """
    Execute JavaScript on a page and return results.

    Args:
        url: URL to run scripts on
        scripts: Single JS string or list of JS strings

    Returns:
        Full CrawlResult with js_execution_result field
    """
    if isinstance(scripts, str):
        scripts = [scripts]
    body = {"url": url, "scripts": scripts}
    return _post("/execute_js", body, timeout=120)

def llm_query(url, question, provider=None, model=None):
    """
    Ask a question about a URL's content using an LLM.

    Args:
        url: URL to use as context
        question: Question to answer
        provider: LLM provider (uses server default if None)
        model: Model name (uses server default if None)

    Returns:
        dict with answer from LLM
    """
    body = {"question": question}
    if provider:
        body["provider"] = provider
    if model:
        body["model"] = model
    return _post(f"/llm/{url}", body, timeout=120)

def submit_crawl_job(urls, webhook_url=None, **kwargs):
    """
    Submit a crawl job for background processing (fire-and-forget).

    Args:
        urls: URL or list of URLs
        webhook_url: URL to notify when job completes

    Returns:
        dict with task_id for status polling
    """
    if isinstance(urls, str):
        urls = [urls]
    body = {"urls": urls}
    if webhook_url:
        body["webhook_url"] = webhook_url
    if kwargs:
        body.update(kwargs)
    return _post("/crawl/job", body, timeout=30)

def get_job_status(task_id):
    """
    Check status of a background crawl job.

    Args:
        task_id: Task ID from submit_crawl_job

    Returns:
        dict with status (pending/running/completed/failed) and results
    """
    return _get(f"/crawl/job/{task_id}", timeout=30)

def health_check():
    """Check if Crawl4AI service is healthy."""
    return _get("/health", timeout=10)

def get_metrics():
    """Get Prometheus-style metrics."""
    r = requests.get(f"{BASE_URL}/metrics", timeout=10)
    return r.text

if __name__ == "__main__":
    print("Crawl4AI Manager loaded")
    print(f"Target: {BASE_URL}")
    try:
        h = health_check()
        print(f"Health: {json.dumps(h, indent=2)}")
    except Exception as e:
        print(f"Health check failed: {e}")
