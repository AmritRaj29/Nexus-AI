from io import BytesIO
from zipfile import ZipFile
from unittest.mock import patch, AsyncMock
from test_api import WorkspaceFixture


class StudioTests(WorkspaceFixture):
    def test_save_and_conflict(self):
        payload = {"files": {"src/a.js": "hello"}, "revision": 0}
        self.assertEqual(self.client.get("/api/studio").json()["files"], {})
        self.assertEqual(
            self.client.put("/api/studio", json=payload).json()["revision"], 1
        )
        self.assertEqual(self.client.put("/api/studio", json=payload).status_code, 409)
        payload.update(revision=1, files={"b.js": "updated"})
        self.assertEqual(
            self.client.put("/api/studio", json=payload).json()["revision"], 2
        )
        self.assertEqual(
            self.client.get("/api/studio").json()["files"], payload["files"]
        )

    def test_path_rules(self):
        for path in (
            "../evil",
            "/usr/a",
            "CON.js",
            "a\\file",
            "C:/folder",
            "a/../b",
            ".git/config",
            "folder.",
            "foo//bar",
            "file\x00name",
        ):
            self.assertEqual(
                self.client.post(
                    "/api/studio/export", json={"files": {path: "x"}, "revision": 0}
                ).status_code,
                422,
                path,
            )

    def test_export(self):
        data = self.client.post(
            "/api/studio/export", json={"files": {"src/a.js": "✓"}, "revision": 0}
        )
        with ZipFile(BytesIO(data.content)) as z:
            self.assertEqual(z.namelist(), ["src/a.js"])
            self.assertEqual(z.read("src/a.js").decode(), "✓")

    def test_proposal_is_not_saved(self):
        with patch("app.studio.get_provider") as get:
            get.return_value.reply = AsyncMock(return_value="```js\nconst n = 3\n```")
            r = self.client.post(
                "/api/studio/propose",
                json=dict(
                    task="change n", model="qwen", path="main.js", content="const n = 2"
                ),
            )
            self.assertIn("+const n = 3", r.json()["diff"])
            self.assertEqual(self.client.get("/api/studio").json()["files"], {})

    def test_reject_incomplete_model_output(self):
        with patch("app.studio.get_provider") as get:
            get.return_value.reply = AsyncMock(return_value="```js\nconst n = ")
            r = self.client.post(
                "/api/studio/propose",
                json=dict(
                    task="change n", model="qwen", path="main.js", content="const n = 2"
                ),
            )
            self.assertEqual(r.status_code, 422)
