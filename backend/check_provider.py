"""Direct integration probe with a fixed, non-personal query. No fallback."""

import sys
import httpx
from app.context import search
from app.config import settings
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
        provider,
        [
            (urlsplit(url).hostname, title[:50].encode("ascii", "replace").decode())
            for url, title, body in results
        ],
    )
    assert any(
        "python" in (title + body).lower() for url, title, body in results
    ), "No relevant result"


if __name__ == "__main__":
    if sys.argv[1] == "both":
        print("Brave mode:", "API" if settings.brave_api_key else "public page")
        failed = False
        for name in ["duckduckgo", "brave"]:
            try:
                check(name)
                print(name, "PASS")
            except (SystemExit, AssertionError) as exc:
                print(name, "FAIL", str(exc))
                failed = True
            except Exception as exc:
                print(name, "FAIL", type(exc).__name__)
                failed = True
        sys.exit(int(failed))
    else:
        check(sys.argv[1])
