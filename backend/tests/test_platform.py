import tempfile, unittest, zipfile, io, subprocess, sys
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
import httpx
from pathlib import Path
import json


class Platform(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        for name, value in [
            ("database_path", str(self.path / "local.db")),
            ("nexus_database_url", None),
        ]:
            p = patch.object(settings, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.c = TestClient(app)

    def test_directory(self):
        c = self.c
        path = "/api/directory"
        self.assertEqual(
            c.get(path, headers={"Origin": "https://example.org"}).status_code, 403
        )
        for i in range(32):
            data = dict(name="Example", email=f"User{i}@example.invalid")
            self.assertEqual(c.post(path, json=data).status_code, 201)
        self.assertEqual(c.post(path, json=data).status_code, 409)
        self.assertEqual(
            c.post(path + "/search", json={"email": "USER31@example.invalid"}).json()[
                "items"
            ][0]["id"],
            32,
        )
        self.assertTrue(c.get(path).json()["more"])
        self.assertEqual(len(c.get(path + "?before=3").json()["items"]), 2)
        data["status"] = "suspended"
        self.assertEqual(c.put(path + "/32?revision=1", json=data).status_code, 200)
        self.assertEqual(c.get(path + "/counts").json(), {"active": 31, "suspended": 1})
        self.assertEqual(c.delete(path + "/32?revision=1").status_code, 409)
        self.assertEqual(c.delete(path + "/32?revision=2").status_code, 200)

    def test_export(self):
        c = self.c
        plan = dict(
            title="Tracker",
            accent="#aabbcc",
            description="Plan work",
            pages=[
                dict(name=n, fields=[dict(name="Time", type="number")])
                for n in ["Today", "Tomorrow"]
            ],
        )
        with patch("app.builder.get_provider") as provider:
            provider.return_value.reply = AsyncMock(return_value=json.dumps(plan))
            self.assertEqual(
                c.post(
                    "/api/apps/plan", json=dict(brief="test app", model="local")
                ).json(),
                plan,
            )
        data = c.post("/api/apps/build", json=plan).json()
        saved = c.post("/api/apps", json=data).json()
        self.assertEqual(c.get("/api/apps/1").json(), saved)
        self.assertEqual(c.post("/api/apps", json=saved).json()["revision"], 2)
        self.assertEqual(c.post("/api/apps", json=saved).status_code, 409)
        z = zipfile.ZipFile(io.BytesIO(c.post("/api/apps/zip", json=data).content))
        z.extractall(self.path)
        data["files"]["server.py"] = "if:"
        self.assertEqual(c.post("/api/apps/check", json=data).status_code, 422)
        data["files"]["../bad"] = "x"
        self.assertEqual(c.post("/api/apps/zip", json=data).status_code, 422)
        with subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import server; s=server.make_server();print(s.server_port,flush=True);s.serve_forever()",
            ],
            cwd=self.path,
            stdout=subprocess.PIPE,
            text=True,
        ) as p:
            try:
                url = "http://127.0.0.1:" + str(int(p.stdout.readline())) + "/api/"
                with httpx.Client(trust_env=False) as h:
                    self.assertEqual(
                        h.post(url + "0", json=dict(values=["abc"])).status_code, 400
                    )
                    self.assertEqual(
                        h.post(url + "0", json=dict(values=["2"])).status_code, 200
                    )
                    self.assertEqual(h.get(url + "1").json(), [])
                    self.assertEqual(
                        h.put(url + "0", json=dict(id=1, values=["3"])).status_code, 200
                    )
                    self.assertEqual(h.get(url + "0").json()[0]["values"], ["3"])
                    self.assertEqual(
                        h.request("DELETE", url + "0", json=dict(id=1)).status_code, 200
                    )
                    self.assertEqual(h.get(url + "0").json(), [])
            finally:
                p.terminate()
