"""Read results from one provider in an isolated browser. No profile or automated verification."""

import sys
import time
from threading import Lock
from urllib.parse import urlencode, urlsplit, parse_qs

import httpx
from playwright.sync_api import sync_playwright, Error, TimeoutError

from app.providers.web import SearchUnavailable, check_response

PAGES = {
    "duckduckgo": (
        "https://duckduckgo.com/",
        'article[data-testid="result"], .result.results_links',
        'a[data-testid="result-title-a"], a.result__a',
        '[data-result="snippet"], [data-testid="result-snippet"], .result__snippet',
    ),
    "brave": (
        "https://search.brave.com/search",
        '[data-type="web"]',
        "a.heading, a:has(.title), a:has(.snippet-title)",
        ".snippet-description, .snippet-content, .generic-snippet .content, .content, .description",
    ),
}
window = Lock()


def read_results(page, provider, query, seconds):
    base, block, anchor, desc = PAGES[provider]
    deadline = time.monotonic() + seconds
    found_at = None
    while time.monotonic() < deadline:
        if page.is_closed():
            raise SearchUnavailable("search window closed")
        try:
            state = page.evaluate(
                """([block, link, snippet]) => {
                  const challenge = Array.from(document.querySelectorAll(
                    '#captcha, #challenge-form, .anomaly-modal, iframe[src*="captcha"]'
                  )).some(el=>el.getClientRects().length)
                  const rows = challenge ? [] : Array.from(document.querySelectorAll(block))
                    .filter(el=>el.getClientRects().length && !el.closest('.result--ad'))
                    .slice(0,10).map(el=>{
                      const a=el.querySelector(link)
                      return {href:a?.href, title:(a?.querySelector('.title,.snippet-title')||a)?.innerText,
                        body:el.querySelector(snippet)?.innerText}
                    })
                  return {url:location.href,rows}
                }""",
                [block, anchor, desc],
            )
        except Error:
            if page.is_closed():
                raise SearchUnavailable("search window closed")
            page.wait_for_timeout(350)
            continue
        location = urlsplit(state["url"])
        if location.scheme != "https" or location.netloc != urlsplit(base).netloc:
            raise SearchUnavailable("search left the selected provider")
        params = parse_qs(location.query)
        if params.get("q") != [query] and state["rows"]:
            raise SearchUnavailable("query changed in the search window")
        rows = []
        for row in state["rows"]:
            if not all((row.get(k) or "").strip() for k in ("href", "title", "body")):
                continue
            try:
                target = urlsplit(row["href"])
                if target.hostname == "duckduckgo.com" and target.path.startswith(
                    "/l/"
                ):
                    row["href"] = parse_qs(target.query).get("uddg", [""])[0]
                    target = urlsplit(row["href"])
                if (
                    target.scheme not in ("http", "https")
                    or not target.hostname
                    or target.username
                    or target.password
                ):
                    continue
            except ValueError:
                continue
            rows.append(row)
        if rows:
            found_at = found_at or time.monotonic()
            if len(rows) >= 2 or time.monotonic() - found_at >= 1:
                return rows
        page.wait_for_timeout(350)
    raise SearchUnavailable(
        "no readable search results before timeout. Check verification or use SETUP-SEARCH.cmd"
    )


def navigate(page, provider, query, visible):
    base = PAGES[provider][0]
    response = page.goto(
        base + "?" + urlencode({"q": query}),
        wait_until="domcontentloaded",
        timeout=15000,
    )
    if not response or urlsplit(page.url).netloc != urlsplit(base).netloc:
        raise SearchUnavailable("unexpected provider redirect")
    if response.status != 200 and not (visible and response.status == 202):
        check_response(
            provider,
            httpx.Response(
                response.status,
                headers=response.headers,
                request=httpx.Request("GET", base),
            ),
        )
        raise SearchUnavailable(f"HTTP {response.status}")
    return read_results(page, provider, query, 90 if visible else 8)


def rendered_search(provider, query, visible=False):
    if visible and not window.acquire(blocking=False):
        raise SearchUnavailable("another search window is active")
    try:
        with sync_playwright() as engine:
            try:
                browser = engine.chromium.launch(
                    channel="msedge" if sys.platform == "win32" else "chrome",
                    headless=not visible,
                )
            except Error:
                if sys.platform != "win32":
                    raise
                browser = engine.chromium.launch(channel="chrome", headless=not visible)
            try:
                page = browser.new_page(accept_downloads=False)
                return navigate(page, provider, query, visible)
            finally:
                browser.close()
    except TimeoutError:
        raise SearchUnavailable("timed out waiting for search results")
    except Error:
        raise SearchUnavailable(
            "search window closed or unavailable. Check Edge or Chrome"
        )
    finally:
        if visible:
            window.release()
