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
        self.enterContext(patch.object(web, "cooldown", {}))

    def test_ddg_instant(self):
        data = {
            "Heading": "Python",
            "AbstractURL": "https://example.org/python",
            "AbstractText": "Python is a language",
        }
        with patch.object(httpx, "get", return_value=rsp(json=data)) as get:
            rows = search("Python", "duckduckgo")
            self.assertEqual(rows[0][0], data["AbstractURL"])
            self.assertEqual(get.call_count, 1)

    def test_ddg_html(self):
        page = '<div class="result web-result"><a href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fpython.org%2F" class="result__a">Python</a><a class="result__snippet">A <b>language</b></a></div>'
        with patch.object(httpx, "get", side_effect=[rsp(json={}), rsp(text=page)]):
            self.assertEqual(
                search("Python"), [("https://python.org/", "Python", "A language")]
            )

    def test_brave_html(self):
        page = '<div data-type="web"><a href="https://example.org"><div class="title">Title</div></a><div class="snippet-description">Example <b>text</b></div></div>'
        with patch.object(httpx, "get", return_value=rsp(text=page)):
            self.assertEqual(
                search("x", "brave"), [("https://example.org", "Title", "Example text")]
            )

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
            httpx, "get", return_value=rsp(429, headers={"Retry-After": "60"})
        ) as get:
            for _ in range(2):
                with self.assertRaisesRegex(web.SearchUnavailable, "rate limited"):
                    search("Example", "brave")
            self.assertEqual(get.call_count, 1)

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
