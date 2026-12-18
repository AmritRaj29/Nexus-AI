from unittest.mock import patch
import test_api
from app.context import extract
from app.database import connect
from io import BytesIO
import base64


class NewFeatures(test_api.WorkspaceFixture):
    def test_chat_controls(self):
        self.client.put("/api/memory", json={"text": "Speak Hinglish"})
        self.client.post(
            "/api/agents", json={"name": "Coach", "text": "Explain simply"}
        )

        async def reply(model, messages):
            self.seen = messages
            yield "Hi"
            yield " there"

        with patch("app.workspace.tokens", reply):
            result = self.client.post(
                "/api/stream", json=dict(question="Example", model="local", agent="1")
            )
        self.assertIn('"cid": 1', result.text)
        self.assertIn("Speak Hinglish", self.seen[0]["content"])
        self.assertIn("Explain simply", self.seen[0]["content"])
        self.client.patch("/api/conversations/1", json={"text": "Demo"})
        self.assertEqual(
            self.client.get("/api/history?q=there").json()[0]["title"], "Demo"
        )
        self.client.delete("/api/conversations/1")
        with connect() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM messages").fetchone()[0], 0
            )
        self.assertEqual(self.client.delete("/api/agents/1").json()["agents"], [])
        self.assertEqual(
            self.client.put("/api/memory", json={"text": ""}).json()["memory"], ""
        )

    def test_interrupted(self):
        async def fail(*args):
            yield "unfinished"
            raise RuntimeError()

        with patch("app.workspace.tokens", fail):
            result = self.client.post(
                "/api/stream", json=dict(question="Example", model="local")
            )
        self.assertIn("error", result.text)
        self.assertEqual(self.client.get("/api/history").json(), [])

    def test_web(self):
        async def reply(*args):
            yield "Source [1]"

        with patch("app.workspace.tokens", reply), patch(
            "app.workspace.search",
            return_value=[("https://example.org", "Title", "Text")],
        ):
            result = self.client.post(
                "/api/stream", json=dict(question="Example", model="local", web=True)
            )
        self.assertIn("https://example.org", result.text)

    def test_documents(self):
        from docx import Document
        from openpyxl import Workbook

        doc = Document()
        doc.add_paragraph("Example")
        sheet = Workbook()
        sheet.active.append(["Example"])
        for name, obj in [("test.docx", doc), ("test.xlsx", sheet)]:
            buf = BytesIO()
            obj.save(buf)
            self.assertIn("Example", extract(name, base64.b64encode(buf.getvalue()))[0])

    def test_slow_vision_check_can_retry(self):
        import asyncio

        async def slow(model):
            await asyncio.sleep(5)

        with patch("app.vision.CHECK_SECONDS", 0.01), patch("app.vision._inspect", slow):
            response = self.client.get("/api/vision")
            self.assertEqual(response.status_code, 504)
            self.assertIn("timed out", response.json()["detail"])
        with patch("app.vision._inspect", return_value="gemma3:4b"):
            self.assertEqual(self.client.get("/api/vision").json()["model"], "gemma3:4b")

    def test_vision_gate(self):
        from PIL import Image
        from unittest.mock import AsyncMock, Mock

        buf = BytesIO()
        Image.new("RGB", (8, 8)).save(buf, format="PNG")
        payload = dict(
            model="text",
            question="Describe",
            name="pic.png",
            file=base64.b64encode(buf.getvalue()).decode(),
        )
        with patch("app.workspace.choose", return_value=None):
            self.assertEqual(
                self.client.post("/api/stream", json=payload).status_code, 400
            )

    def test_web_failure_does_not_invent_results(self):
        with patch("app.workspace.search", return_value=[]):
            result = self.client.post(
                "/api/stream", json=dict(question="query", model="local", web=True)
            )
        self.assertIn("No search results", result.text)
        self.assertEqual(self.client.get("/api/history").json(), [])

    def test_fallback_and_query_boundary(self):
        async def reply(model, messages):
            yield "Result [1]"

        q = "x" * 405
        self.client.put("/api/memory", json={"text": "private preference"})
        with patch("app.workspace.tokens", reply), patch(
            "app.workspace.search",
            side_effect=[
                TimeoutError(),
                [],
                [("https://example.org", "Title", "Text")],
            ],
        ) as search:
            response = self.client.post(
                "/api/stream", json=dict(question=q, model="text", web=True)
            )
        self.assertEqual(
            [c.args for c in search.call_args_list],
            [(q[:400], engine) for engine in ["duckduckgo", "brave", "wikipedia"]],
        )
        self.assertIn("Wikipedia", response.text)
        self.assertIn("https://example.org", response.text)

    def test_private_turn_and_image_routing(self):
        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (8, 8)).save(buf, format="PNG")

        async def reply(model, messages):
            self.selected = model
            self.image = messages[-1]["images"][0]
            self.instructions = messages[0]["content"]
            self.prompt = messages[-1]["content"]
            yield "Picture"

        with patch("app.workspace.search") as search, patch(
            "app.workspace.choose", return_value="gemma3:4b"
        ), patch("app.workspace.tokens", reply):
            r = self.client.post(
                "/api/stream",
                json=dict(
                    model="text",
                    question="Read it in Hinglish",
                    file=base64.b64encode(buf.getvalue()).decode(),
                    name="image.png",
                ),
            )
        search.assert_not_called()
        self.assertEqual(self.selected, "gemma3:4b")
        self.assertTrue(base64.b64decode(self.image).startswith(b"\x89PNG"))
        self.assertIn("checkmark", self.instructions)
        self.assertIn("Roman Hindi", self.prompt)
        self.assertNotIn("Roman Hindi", r.text)
        self.assertIn("Picture", r.text)

    def test_screenshot_detail(self):
        from PIL import Image
        from app.context import extract
        buf = BytesIO()
        Image.new("RGB", (1513, 944)).save(buf, format="PNG")
        _, image = extract("screen.png", base64.b64encode(buf.getvalue()).decode())
        with Image.open(BytesIO(base64.b64decode(image))) as result:
            self.assertEqual(result.size, (1513, 944))
            self.assertEqual(result.format, "PNG")

    def test_install_requires_explicit_choice(self):
        self.assertEqual(self.client.post("/api/vision/install").status_code, 400)
        self.assertEqual(
            self.client.post(
                "/api/vision/install", headers={"X-Nexus-Install": "unknown"}
            ).status_code,
            400,
        )

    def test_auto_select_ignores_cloud(self):
        from unittest.mock import Mock, AsyncMock
        import httpx

        tags = httpx.Response(
            200,
            request=httpx.Request("GET", "http://localhost"),
            json={
                "models": [
                    {"name": "remote-cloud"},
                    {"name": "text"},
                    {"name": "vision"},
                ]
            },
        )

        async def show(url, json):
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "capabilities": (
                        ["vision"] if json["model"] == "vision" else ["completion"]
                    )
                },
            )

        with patch(
            "app.vision.httpx.AsyncClient.get", new=AsyncMock(return_value=tags)
        ), patch("app.vision.httpx.AsyncClient.post", side_effect=show) as calls:
            result = self.client.get("/api/vision?model=text")
        self.assertEqual(result.json()["model"], "vision")
        self.assertEqual(
            [x.kwargs["json"]["model"] for x in calls.call_args_list],
            ["text", "vision"],
        )
