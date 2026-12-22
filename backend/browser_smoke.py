"""Offline Chromium fixtures for the result reader. Never requests a public provider."""

import os
from playwright.sync_api import sync_playwright
from app.providers.rendered import navigate, SearchUnavailable


def test(browser, provider):
    page = browser.new_page()
    if provider == "brave":
        row = '<div data-type="web"><a class="heading" href="https://example.org/{}">Example</a><div class="snippet-description">Python example</div></div>'
    else:
        row = '<article data-testid="result"><a data-testid="result-title-a" href="https://example.org/{}">Example</a><div data-result="snippet">Python example</div></article>'
    results = row.format(1) + row.format(2)
    # Simulate a page updating after verification. Never interact with a real challenge.
    html = (
        '<div id="challenge-form">Verification</div>'
        + row.format(0)
        + "<script>setTimeout(()=>document.body.innerHTML=\x60"
        + results
        + "\x60,550)</script>"
    )
    page.route(
        "**/*",
        lambda route: route.fulfill(status=202, content_type="text/html", body=html),
    )
    rows = navigate(page, provider, "Python", True)
    assert [x["href"] for x in rows] == [
        "https://example.org/1",
        "https://example.org/2",
    ]
    page.unroute("**/*")
    page.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html",
            body=results + "<script>history.replaceState({},'','?q=changed')</script>",
        ),
    )
    try:
        navigate(page, provider, "Python", True)
    except SearchUnavailable as exc:
        assert "query changed" in str(exc)
    else:
        raise AssertionError("accepted changed search")
    page.close()
    print(provider, "browser fixtures passed")


if __name__ == "__main__":
    with sync_playwright() as engine:
        exe = os.environ.get("NEXUS_TEST_CHROMIUM")
        browser = engine.chromium.launch(
            **({"executable_path": exe} if exe else {"channel": "chrome"})
        )
        for provider in ("duckduckgo", "brave"):
            test(browser, provider)
        browser.close()
