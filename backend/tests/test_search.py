import httpx
from unittest.mock import patch
from pydantic import SecretStr
import test_api
from app.context import search
from app.providers import web


def rsp(status=200, **kwargs):
    return httpx.Response(
        status, request=httpx.Request("GET", "https://example.com"), **kwargs
    )


class SearchTests(test_api.WorkspaceFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(web.settings, "brave_api_key", None))
        self.enterContext(patch.object(web.settings, "nexus_serpapi_key", None))
        self.enterContext(patch.object(web, "cooldown", {}))

    def test_ddg_instant(self):
        data = {
            "Heading": "Python",
            "AbstractURL": "https://example.org/python",
            "AbstractText": "Python is a language",
        }
        with patch.object(httpx, "get", return_value=rsp(json=data)) as get:
            rows = search("Python", "instant")
            self.assertEqual(rows[0][0], data["AbstractURL"])
            self.assertEqual(get.call_count, 1)

    def test_ddg_html(self):
        page = '<table><tr><td><a class="result-link" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fpython.org%2F">Python</a></td></tr><tr><td class="result-snippet">A language</td></tr></table>'
        self.assertEqual(
            web.parse_page("duckduckgo", page)[0]["href"], "https://python.org/"
        )

    def test_brave_html(self):
        page = '<div data-type="web"><a href="https://example.org"><div class="title">Title</div></a><div class="snippet-description">Example <b>text</b></div></div>'
        self.assertEqual(web.parse_page("brave", page)[0]["title"], "Title")

    def test_brave_official(self):
        data = {
            "web": {
                "results": [
                    dict(
                        title="Java",
                        description="<strong>Java</strong> API",
                        url="https://example.org/api",
                    )
                ]
            }
        }
        with patch.object(
            web.settings, "brave_api_key", SecretStr("fixture")
        ), patch.object(httpx, "get", return_value=rsp(json=data)) as get:
            self.assertEqual(search("Java", "brave")[0][2], "Java API")
            self.assertEqual(
                get.call_args.args[0], "https://api.search.brave.com/res/v1/web/search"
            )
            self.assertEqual(
                get.call_args.kwargs["headers"]["X-Subscription-Token"], "fixture"
            )

    def test_rate_limit(self):
        with patch.object(
            web.settings, "brave_api_key", SecretStr("test")
        ), patch.object(
            httpx, "get", return_value=rsp(429, headers={"Retry-After": "60"})
        ) as get:
            for _ in range(2):
                with self.assertRaisesRegex(web.SearchUnavailable, "rate limited"):
                    search("Example", "brave")
            self.assertEqual(get.call_count, 1)

    def test_ddg_challenge_pauses_route(self):
        with patch.object(
            httpx, "get", return_value=rsp(202, text='<form id="challenge-form">')
        ) as get:
            with self.assertRaisesRegex(web.SearchUnavailable, "verification page"):
                search("Example", "duckduckgo")
            with self.assertRaisesRegex(web.SearchUnavailable, "paused"):
                search("Example", "duckduckgo")
            self.assertEqual(get.call_count, 1)

    def test_no_assumed_retry_header(self):
        with self.assertRaisesRegex(web.SearchUnavailable, "NEXUS default"):
            web.check_response("brave", rsp(429))
        with self.assertRaisesRegex(web.SearchUnavailable, "45s .*provider"):
            web.check_response("brave", rsp(429, headers={"Retry-After": "45"}))

    def test_provider_lock(self):
        with patch(
            "app.workspace.search", side_effect=web.SearchUnavailable("HTTP 202")
        ) as run:
            result = self.client.post(
                "/api/stream",
                json=dict(
                    model="local", web=True, question="latest news", engine="duckduckgo"
                ),
            )
            run.assert_called_once_with("latest news", "duckduckgo")
            self.assertIn("DuckDuckGo: HTTP 202", result.text)
            self.assertEqual(self.client.get("/api/history").json(), [])

    def test_challenge_is_not_a_result(self):
        with self.assertRaises(web.SearchUnavailable):
            web.parse_page("brave", "<html><title>CAPTCHA</title></html>")

    def test_direct_full_search_never_uses_topic_summary(self):
        page = (
            "<table>"
            + "".join(
                f'<tr><td><a href="https://example.org/{i}" class="result-link">Example {i}</a></td></tr><tr><td class="result-snippet">Result snippet {i}</td></tr>'
                for i in range(2)
            )
            + "</table>"
        )
        with patch.object(web, "instant_answer") as summary, patch.object(
            httpx, "get", return_value=rsp(text=page)
        ):
            self.assertEqual(len(search("Python", "duckduckgo")), 2)
            summary.assert_not_called()

    def test_import_replaces_network_and_preserves_attribution(self):
        async def answer(model, messages):
            self.assertIn("Verified text from page", messages[-1]["content"])
            yield "Answer"

        payload = dict(
            model="text",
            web=True,
            engine="brave",
            question="Explain",
            pasted=[
                dict(
                    href="https://example.org/test",
                    title="Test",
                    body="Verified text from page",
                )
            ],
        )
        with patch("app.workspace.search") as direct, patch(
            "app.workspace.tokens", answer
        ):
            r = self.client.post("/api/stream", json=payload)
            direct.assert_not_called()
            self.assertIn("Pasted by user", r.text)
            self.assertIn("https://example.org/test", r.text)
            payload["pasted"][0]["href"] = "javascript:void(0)"
            self.assertEqual(
                self.client.post("/api/stream", json=payload).status_code, 422
            )

    def test_configured_engines_use_organic_results_only(self):
        content = dict(
            organic_results=[
                dict(
                    link="https://example.org/a",
                    title="Example",
                    snippet="A real excerpt",
                )
            ],
            ads=[{"title": "ad"}],
        )
        with patch.object(
            web.settings, "nexus_serpapi_key", SecretStr("fixture")
        ), patch.object(httpx, "get", return_value=rsp(json=content)) as get:
            for engine in ["duckduckgo", "brave"]:
                self.assertEqual(
                    search("Python", engine),
                    [("https://example.org/a", "Example", "A real excerpt")],
                )
                self.assertEqual(get.call_args.kwargs["params"]["engine"], engine)
                self.assertEqual(
                    get.call_args.args[0], "https://serpapi.com/search.json"
                )

    def test_key_not_in_failure(self):
        with patch.object(
            web.settings, "nexus_serpapi_key", SecretStr("fixture")
        ), patch.object(httpx, "get", return_value=rsp(401, json={"error": "fixture"})):
            with self.assertRaises(web.SearchUnavailable) as failure:
                search("Python", "duckduckgo")
            self.assertNotIn("fixture", str(failure.exception))

    def test_explicit_browser_search_returns_selected_sources(self):
        async def answer(model, messages):
            self.assertIn("Python language", messages[-1]["content"])
            yield "Answer [1]"

        for provider in ("duckduckgo", "brave"):
            rows = [
                dict(href="https://python.org/", title="Python", body="Python language")
            ]
            with patch(
                "app.providers.rendered.rendered_search", return_value=rows
            ) as read, patch("app.workspace.tokens", answer):
                r = self.client.post(
                    "/api/stream",
                    json=dict(
                        question="Python",
                        web=True,
                        visible_search=True,
                        engine=provider,
                        model="text",
                    ),
                )
                read.assert_called_once_with(provider, "Python", visible=True)
                self.assertIn("(browser)", r.text)
                self.assertIn("https://python.org/", r.text)

    def test_configured_search_skips_window(self):
        with patch.object(
            web.settings, "nexus_serpapi_key", SecretStr("fixture")
        ), patch("app.providers.rendered.rendered_search") as browser, patch(
            "app.providers.serp.query", return_value=[]
        ) as api:
            for provider in ("duckduckgo", "brave"):
                search("Python", provider, visible=True)
                api.assert_called_with(provider, "Python")
            browser.assert_not_called()

    def test_browser_rate_limit_stops_before_parsing(self):
        from app.providers.rendered import navigate
        from unittest.mock import Mock

        page = Mock(url="https://search.brave.com/search?q=Python")
        page.goto.return_value = Mock(status=429, headers={"retry-after": "30"})
        with self.assertRaisesRegex(web.SearchUnavailable, "HTTP 429"):
            navigate(page, "brave", "Python", True)
        page.evaluate.assert_not_called()
        with self.assertRaisesRegex(web.SearchUnavailable, "paused"):
            search("Python", "brave", visible=True)
