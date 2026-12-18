"""Direct integration probe with a fixed, non-personal query. No fallback."""

import sys
import httpx
from app.context import search
from app.providers.web import SearchUnavailable
from urllib.parse import urlsplit


def check(provider):
    try:
        results = search("Python (programming language)", provider)
    except httpx.HTTPStatusError as e:
        raise SystemExit(f"{provider}: HTTP {e.response.status_code}")
    except (SearchUnavailable, httpx.RequestError) as e:
        raise SystemExit(f"{provider}: {e}")
    print(
        provider, [(urlsplit(url).hostname, title[:50]) for url, title, body in results]
    )
    assert any(
        "python" in (title + body).lower() for url, title, body in results
    ), "No relevant result"


if __name__ == "__main__":
    check(sys.argv[1])
