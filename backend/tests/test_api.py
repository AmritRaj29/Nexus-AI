import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app, settings


class WorkspaceFixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(
            patch.object(settings, "database_path", str(Path(tmp.name) / "test.db"))
        )
        self.client = self.enterContext(TestClient(app))
        self.payload = {"messages": [{"role": "user", "content": "Explain a stack"}]}


class WorkspaceTests(WorkspaceFixture):
    def test_saved_turn(self):
        with patch("app.main.get_provider") as factory:
            factory.return_value.reply = AsyncMock(return_value="Last in, first out.")
            response = self.client.post("/api/chat", json=self.payload)
        cid = response.json()["conversation_id"]
        saved = self.client.get(f"/api/conversations/{cid}").json()["messages"]
        self.assertEqual([m["role"] for m in saved], ["user", "assistant"])
        self.assertEqual(saved[-1]["content"], response.json()["reply"])

    def test_provider_failure_leaves_history_empty(self):
        with patch("app.main.get_provider") as factory:
            factory.return_value.reply = AsyncMock(side_effect=RuntimeError("offline"))
            self.assertEqual(
                self.client.post("/api/chat", json=self.payload).status_code, 503
            )
        self.assertEqual(
            self.client.get("/api/conversations").json()["conversations"], []
        )

    def test_calculator(self):
        def compute(expr):
            return self.client.post(
                "/api/plugins/calculator/run", json={"payload": {"expression": expr}}
            )

        self.assertEqual(compute("12*(8+4)").json()["result"]["result"], 144)
        self.assertEqual(compute("print(1)").status_code, 400)
        self.assertEqual(compute("1/0").status_code, 400)

    def test_reject_system_role(self):
        payload = {"messages": [{"role": "system", "content": "test"}]}
        self.assertEqual(self.client.post("/api/chat", json=payload).status_code, 422)
