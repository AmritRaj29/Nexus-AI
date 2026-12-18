"""Search in a clean browser context, with no saved profile or account cookies."""

import sys
from urllib.parse import urlencode, urlsplit
from playwright.sync_api import sync_playwright, Error, TimeoutError

from app.providers.web import SearchUnavailable, check_response

PAGES = {
    "duckduckgo": (
        "https://duckduckgo.com/",
        'article[data-testid="result"]',
        'a[data-testid="result-title-a"]',
        '[data-result="snippet"], [data-testid="result-snippet"]',
    ),
    "brave": (
        "https://search.brave.com/search",
        '[data-type="web"]',
        "a.heading, a:has(.title)",
        ".snippet-description, .snippet-content, .generic-snippet .content, .content",
    ),
}


def read_results(page, provider):
    _, block, anchor, desc = PAGES[provider]
    page.wait_for_selector(
        block + ", #captcha, #challenge-form, .anomaly-modal", timeout=8500
    )
    if page.locator("#captcha, #challenge-form, .anomaly-modal").count():
        raise SearchUnavailable("provider requires interaction")
    rows = page.locator(block).evaluate_all(
        """(blocks, [link, snippet]) => blocks.slice(0,10).map(block => {
      const a = block.querySelector(link)
      const text = block.querySelector(snippet)
      return {href:a?.href, title:(a?.querySelector('.title') || a)?.innerText,body:text?.innerText}
    })""",
        [anchor, desc],
    )
    return [r for r in rows if r.get("title") and r.get("body") and r.get("href")]


def rendered_search(provider, query):
    base = PAGES[provider][0]
    try:
        with sync_playwright() as engine:
            try:
                browser = engine.chromium.launch(
                    channel="msedge" if sys.platform == "win32" else "chrome"
                )
            except Error:
                if sys.platform != "win32":
                    raise
                browser = engine.chromium.launch(channel="chrome")
            try:
                page = browser.new_page(accept_downloads=False)
                response = page.goto(
                    base + "?" + urlencode({"q": query}),
                    wait_until="domcontentloaded",
                    timeout=12000,
                )
                if (
                    not response
                    or urlsplit(page.url).hostname != urlsplit(base).hostname
                ):
                    raise SearchUnavailable("unexpected provider redirect")
                if response.status != 200:
                    import httpx

                    check_response(
                        provider,
                        httpx.Response(
                            response.status,
                            headers=response.headers,
                            request=httpx.Request("GET", base),
                        ),
                    )
                    raise SearchUnavailable(f"HTTP {response.status}")
                return read_results(page, provider)
            finally:
                browser.close()
    except TimeoutError:
        raise SearchUnavailable("timed out waiting for search results")
    except Error:
        raise SearchUnavailable(
            "browser search unavailable. Check Edge or Chrome and your connection"
        )
