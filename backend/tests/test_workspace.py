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
        with patch(
            "app.workspace.httpx.AsyncClient.post",
            new=AsyncMock(
                return_value=Mock(json=lambda: {"capabilities": ["completion"]})
            ),
        ):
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
