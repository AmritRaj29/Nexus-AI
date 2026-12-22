"""Independent search adapters. Do not follow result links or bypass challenges."""

from urllib.parse import urlsplit, parse_qs, urljoin
import httpx
import time
from email.utils import parsedate_to_datetime
from lxml import html
from app.config import settings
from app.providers import serp


class SearchUnavailable(Exception):
    pass


def plain(el):
    return " ".join(el.text_content().split())


def parse_page(provider, content):
    root = html.fromstring(content)
    if (
        root.xpath('//*[@id="challenge-form" or @id="anomaly-modal" or @id="captcha"]')
        or "captcha" in root.findtext("head/title", "").lower()
    ):
        raise SearchUnavailable("verification required")
    if provider == "duckduckgo":
        rows = []
        for link in root.xpath('//a[contains(@class,"result-link")]'):
            snippet = link.xpath(
                'ancestor::tr[1]/following-sibling::tr[1]//td[contains(@class,"result-snippet")]'
            )
            if not snippet:
                continue
            url = link.get("href", "")
            try:
                target = urlsplit(urljoin("https://lite.duckduckgo.com", url))
            except ValueError:
                continue
            if target.hostname in ("duckduckgo.com", "lite.duckduckgo.com"):
                url = parse_qs(target.query).get("uddg", [""])[0]
            rows.append(dict(href=url, title=plain(link), body=plain(snippet[0])))
        if not rows:
            raise SearchUnavailable("No readable DuckDuckGo Lite results")
        return rows
    blocks = root.xpath('//*[@data-type="web" or @data-type="infobox-web"]')
    anchor = './/a[@href][.//*[contains(@class,"title")] or contains(@class,"heading")]'
    snippet = './/*[contains(@class,"snippet-description") or contains(@class,"content") or contains(@class,"desc")]'
    rows = []
    for block in blocks:
        links = block.xpath(anchor)
        bodies = block.xpath(snippet)
        if not links or not bodies:
            continue
        link = links[0]
        url = link.get("href", "")
        titles = link.xpath('.//*[contains(@class,"title")]')
        rows.append(
            dict(
                href=url,
                title=plain(titles[-1] if titles else link),
                body=plain(bodies[0]),
            )
        )
    if not rows:
        raise SearchUnavailable(
            f"No readable results ({len(blocks)} result containers)"
        )
    return rows


def instant_answer(query):
    response = httpx.get(
        "https://api.duckduckgo.com/",
        params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        timeout=4,
    )
    response.raise_for_status()
    data = response.json()
    if data.get("AbstractText") and data.get("AbstractURL"):
        return [
            dict(
                href=data["AbstractURL"],
                title="DuckDuckGo Instant Answer • "
                + str(data.get("Heading") or query),
                body=data["AbstractText"],
            )
        ]
    return [
        dict(
            href=row.get("FirstURL"),
            title="DuckDuckGo Instant Answer",
            body=row.get("Text"),
        )
        for row in data.get("Results", [])
        if row.get("FirstURL") and row.get("Text")
    ]


cooldown = {}


def check_response(provider, response):
    if response.status_code == 429:
        header = response.headers.get("retry-after", "")
        source = "provider Retry-After"
        try:
            seconds = int(header)
        except ValueError:
            try:
                seconds = int(parsedate_to_datetime(header).timestamp() - time.time())
            except (ValueError, TypeError, OverflowError):
                seconds = 120
                source = "NEXUS default"
        cooldown[provider] = time.monotonic() + max(1, seconds)
        raise SearchUnavailable(
            f"rate limited (HTTP 429). Wait {max(1,seconds)}s ({source})"
        )
    response.raise_for_status()


def browser_mode(provider):
    return provider in ("brave", "duckduckgo") and not serp.enabled(provider) and not (
        provider == "brave" and settings.brave_api_key
    )


def lookup(query, provider, visible=False):
    key = "brave-api" if provider == "brave" and settings.brave_api_key else provider
    if serp.enabled(provider):
        key = "serpapi"
    remaining = cooldown.get(key, 0) - time.monotonic()
    if remaining > 0:
        raise SearchUnavailable(f"rate limited or paused. Retry after {int(remaining)+1}s")
    if key == "serpapi":
        return serp.query(provider, query)
    if provider == "instant":
        return instant_answer(query)
    if key == "brave" or (visible and key == "duckduckgo"):
        from app.providers.rendered import rendered_search

        return rendered_search(provider, query, visible=visible)
    return web_results(query, provider)


def web_results(query, provider):
    headers = {
        "User-Agent": "NexusAI/0.3.7 (+https://github.com/AmritRaj29/Nexus-AI)",
        "Accept-Language": "en-US,en;q=0.9",
    }
    params = {"q": query}
    if provider == "brave" and settings.brave_api_key:
        response = httpx.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={**params, "count": 5},
            headers={
                "X-Subscription-Token": settings.brave_api_key.get_secret_value(),
                "Accept": "application/json",
            },
            timeout=6,
        )
        check_response("brave-api", response)
        rows = response.json().get("web", {}).get("results", [])
        return [
            dict(
                title=r.get("title", ""),
                href=r.get("url", ""),
                body=plain(html.fromstring(r.get("description") or "<span/>")),
            )
            for r in rows
        ]
    if provider != "duckduckgo":
        raise SearchUnavailable("Unknown search provider")
    url = "https://lite.duckduckgo.com/lite/"
    response = httpx.get(url, params=params, headers=headers, timeout=6)
    check_response(provider, response)
    if response.status_code == 202:
        # A challenge may also contain links. Never present these as search hits.
        body = response.text.lower()
        challenge = any(marker in body for marker in ("challenge-form", "anomaly-modal", "captcha"))
        reason = "verification page" if challenge else "no confirmed results"
        cooldown[provider] = time.monotonic() + 120
        raise SearchUnavailable(f"HTTP 202 ({reason}). NEXUS will pause this route for 120s.")
    if response.status_code != 200:
        raise SearchUnavailable(f"HTTP {response.status_code}")
    return parse_page(provider, response.text)
