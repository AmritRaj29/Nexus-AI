"""Explicitly configured API transport. Never log request URLs or provider error payloads."""

import httpx
from app.config import settings


def enabled(provider):
    return bool(
        settings.nexus_serpapi_key
        and provider in ("brave", "duckduckgo")
        and not (provider == "brave" and settings.brave_api_key)
    )


def query(provider, question):
    from app.providers.web import check_response, SearchUnavailable

    try:
        response = httpx.get(
            "https://serpapi.com/search.json",
            params={
                "engine": provider,
                "q": question,
                "api_key": settings.nexus_serpapi_key.get_secret_value(),
            },
            timeout=20,
            follow_redirects=False,
        )
        check_response("serpapi", response)
        data = response.json()
    except httpx.HTTPStatusError as e:
        raise SearchUnavailable(
            f"SerpApi HTTP {e.response.status_code}. Check key and quota."
        ) from None
    except (ValueError, httpx.RequestError):
        raise SearchUnavailable(
            "SerpApi unavailable. Check the network and retry."
        ) from None
    if not isinstance(data, dict) or data.get("error"):
        raise SearchUnavailable("SerpApi request failed. Check your account and quota.")
    return [
        dict(href=r.get("link"), title=r.get("title"), body=r.get("snippet"))
        for r in data.get("organic_results", [])
        if r.get("title") and r.get("snippet")
    ]
