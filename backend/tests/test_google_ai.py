import base64
import json
from unittest.mock import AsyncMock, patch

import httpx
from pydantic import SecretStr

from app.config import settings
from app.providers import google_ai as ga
from test_api import WorkspaceFixture
from test_sites import sample


class GoogleTests(WorkspaceFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(
            patch.object(settings, "gemini_api_key", SecretStr("private-test"))
        )
        self.model = next(iter(ga.TEXT))
        self.clip = dict(prompt="Rain", seconds=3, ratio="9:16")
        self.confirm = {"X-Nexus-Paid-Video": "confirmed"}
        self.post = self.enterContext(
            patch.object(httpx.AsyncClient, "post", new=AsyncMock())
        )

    def respond(self, block, status=200):
        self.post.return_value = httpx.Response(
            status,
            request=httpx.Request("POST", ga.ENDPOINT),
            json={
                "status": "completed",
                "candidates": [{"content": {"parts": [block]}}],
                "steps": [{"type": "model_output", "content": [block]}],
            },
        )

    def test_text_and_code(self):
        self.respond(dict(type="text", text="print(42)"))
        r = self.client.post(
            "/api/stream", json=dict(model=self.model, question="print 42")
        )
        self.assertIn("print(42)", r.text)
        r = self.client.post(
            "/api/studio/propose",
            json=dict(
                path="a.py", content="print(1)", task="print 42", model=self.model
            ),
        )
        self.assertEqual(r.status_code, 200, r.text)
        kwargs = self.post.call_args.kwargs
        assert self.post.call_args.args[0].endswith("/gemini-helium:generateContent")
        self.assertEqual(kwargs["json"]["contents"][0]["role"], "user")
        self.assertNotIn("private-test", str(kwargs["json"]))

    def test_site(self):
        self.respond(dict(type="text", text=json.dumps(sample())))
        with patch("app.sites.inspect_site", return_value={"content": "ok"}):
            r = self.client.post(
                "/api/studio/website", json=dict(task="Bakery", model=self.model)
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.post.assert_awaited_once()

    def test_video_guards(self):
        self.assertEqual(
            self.client.post("/api/video", json=self.clip).status_code, 400
        )
        with patch.object(settings, "gemini_api_key", None):
            self.assertEqual(
                self.client.post(
                    "/api/video", headers=self.confirm, json=self.clip
                ).status_code,
                400,
            )
        self.assertEqual(
            self.client.post(
                "/api/video", headers=self.confirm, json={**self.clip, "seconds": 16}
            ).status_code,
            422,
        )
        self.post.assert_not_awaited()

    def test_video_download(self):
        raw = b"\0\0\0\x18ftypisom"
        self.respond(
            dict(
                type="video", mime_type="video/mp4", data=base64.b64encode(raw).decode()
            )
        )
        r = self.client.post("/api/video", headers=self.confirm, json=self.clip)
        self.assertEqual(r.content, raw)
        self.assertEqual(
            self.post.call_args.kwargs["json"]["response_format"],
            dict(type="video", duration="3s", aspect_ratio="9:16"),
        )

    def test_quota_never_retried(self):
        self.respond({"error": "private-test"}, 429)
        r = self.client.post("/api/video", headers=self.confirm, json=self.clip)
        self.assertEqual(r.status_code, 429)
        self.assertNotIn("private-test", r.text)
        self.post.assert_awaited_once()

    def test_discovery_and_flash(self):
        name = "gemini-3.5-flash-lite"
        entry = {
            "name": "models/" + name,
            "supportedGenerationMethods": ["generateContent"],
        }
        pages = [
            {
                "models": [
                    {
                        "name": "models/gemini-helium",
                        "supportedGenerationMethods": ["embedContent"],
                    }
                ],
                "nextPageToken": "next",
            },
            {"models": [entry]},
        ]
        with patch.object(
            httpx.AsyncClient,
            "get",
            new=AsyncMock(side_effect=[httpx.Response(200, json=p) for p in pages]),
        ), patch("app.main.get_provider") as factory:
            factory.return_value.list_models = AsyncMock(
                return_value=[{"name": "local"}]
            )
            data = self.client.get("/api/models").json()
            self.assertEqual(
                [x["id"] for x in data["models"]], ["local", "Google · " + name]
            )
            self.post.assert_not_awaited()
        self.respond({"text": "hello"})
        r = self.client.post(
            "/api/stream", json={"question": "Hi", "model": "Google · " + name}
        )
        self.assertIn("hello", r.text)
        self.assertTrue(self.post.call_args.args[0].endswith(name + ":generateContent"))

    def test_catalog_error_keeps_local(self):
        error = {
            "error": {
                "message": "private-test",
                "details": [{"reason": "API_KEY_INVALID"}],
            }
        }
        with patch.object(
            httpx.AsyncClient,
            "get",
            new=AsyncMock(return_value=httpx.Response(400, json=error)),
        ), patch("app.main.get_provider") as factory:
            factory.return_value.list_models = AsyncMock(
                return_value=[{"name": "local"}]
            )
            data = self.client.get("/api/models").json()
            self.assertEqual(data["models"][0]["id"], "local")
            self.assertIn("Invalid or expired", data["google_notice"])
            self.assertNotIn("private-test", str(data))

    def test_missing_model_no_retry(self):
        self.respond({}, 404)
        r = self.client.post(
            "/api/stream", json={"question": "Hi", "model": self.model}
        )
        self.assertIn("HTTP 404", r.text)
        self.post.assert_awaited_once()
