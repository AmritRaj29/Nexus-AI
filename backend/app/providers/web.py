"""Independent search adapters. Do not follow result links or bypass challenges."""

from urllib.parse import urlsplit, parse_qs, urljoin
import httpx
from lxml import html
from app.config import settings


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
        blocks = root.xpath(
            '//div[contains(concat(" ",normalize-space(@class)," ")," result ")]'
        )
        anchor = './/a[contains(@class,"result__a")]'
        snippet = './/*[contains(@class,"result__snippet")]'
    else:
        blocks = root.xpath('//*[@data-type="web" or @data-type="infobox-web"]')
        anchor = (
            './/a[@href][.//*[contains(@class,"title")] or contains(@class,"heading")]'
        )
        snippet = './/*[contains(@class,"snippet-description") or contains(@class,"content") or contains(@class,"desc")]'
    rows = []
    for block in blocks:
        links = block.xpath(anchor)
        bodies = block.xpath(snippet)
        if not links or not bodies:
            continue
        link = links[0]
        url = link.get("href", "")
        if provider == "duckduckgo":
            target = urlsplit(urljoin("https://duckduckgo.com", url))
            if target.hostname in ("duckduckgo.com", "html.duckduckgo.com"):
                url = parse_qs(target.query).get("uddg", [""])[0]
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


def lookup(query, provider):
    headers = {
        "User-Agent": "NexusAI/0.3.2 (+https://github.com/AmritRaj29/Nexus-AI)",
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
        response.raise_for_status()
        rows = response.json().get("web", {}).get("results", [])
        return [
            dict(
                title=r.get("title", ""),
                href=r.get("url", ""),
                body=plain(html.fromstring(r.get("description") or "<span/>")),
            )
            for r in rows
        ]
    url = {
        "duckduckgo": "https://html.duckduckgo.com/html/",
        "brave": "https://search.brave.com/search",
    }[provider]
    response = httpx.get(url, params=params, headers=headers, timeout=6)
    response.raise_for_status()
    if response.status_code != 200:
        raise SearchUnavailable(f"HTTP {response.status_code}")
    return parse_page(provider, response.text)
