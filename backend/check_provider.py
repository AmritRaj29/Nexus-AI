"""Direct integration probe with a fixed, non-personal query. No fallback."""

import sys
import httpx
from app.context import search
from app.config import settings
from app.providers import serp
from app.providers.web import SearchUnavailable, browser_mode
from urllib.parse import urlsplit


def check(provider):
    try:
        visible = "--browser" in sys.argv and browser_mode(provider)
        if visible:
            print(
                provider,
                "Opening a temporary window. Complete verification if asked.",
                flush=True,
            )
        results = search(
            "Python programming tutorials for beginners", provider, visible=visible
        )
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
    if len({url for url, title, body in results if title.strip() and body.strip()}) < 2:
        raise SystemExit(
            f"{provider}: need two full results with titles, snippets and unique URLs"
        )
    if not any("python" in (title + body).lower() for url, title, body in results):
        raise SystemExit("No relevant result")


if __name__ == "__main__":
    if sys.argv[1] == "both":
        print(
            "Engines via SerpApi:",
            [p for p in ("duckduckgo", "brave") if serp.enabled(p)],
        )
        if settings.brave_api_key:
            print("Brave uses the official API")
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
        if failed:
            if not settings.nexus_serpapi_key:
                print(
                    "Optional: run SETUP-SEARCH.cmd to use your own SerpApi key, then restart NEXUS."
                )
                print(
                    "Without a key, use Web > Open in browser and Paste browser results."
                )
            else:
                print(
                    "Check provider messages, account quota and network. Never share your key."
                )
        sys.exit(int(failed))
    else:
        check(sys.argv[1])
        print(sys.argv[1], "PASS")
