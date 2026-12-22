"""Two unrelated briefs, real local inference and actual browser layout checks."""

import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app, settings

with tempfile.TemporaryDirectory() as tmp:
    settings.database_path = str(Path(tmp) / "test.db")
    with TestClient(app) as client:
        outputs = []
        for brand, brief in [
            (
                "Northstar",
                "Build a dark blue technical site for Northstar, a Java practice app. Show a learning path and an FAQ.",
            ),
            (
                "Cedar",
                "Create a light editorial website for Cedar, a bakery. Use orange, a sunrise motif, a menu and a story section.",
            ),
        ]:
            r = client.post(
                "/api/studio/website", json={"model": "qwen2.5:3b", "task": brief}
            )
            data = r.json()
            if r.status_code != 200:
                raise RuntimeError(data["detail"])
            assert brand.lower() in data["content"].lower()
            assert data["checked"] == [360, 685, 1366] and not data["issues"], data[
                "issues"
            ]
            d = data["design"]
            print(
                brand,
                d["theme"],
                d["accent"],
                d["composition"],
                [s["heading"] for s in d["sections"]],
                data["checked"],
                flush=True,
            )
            outputs.append(d)
        assert outputs[0]["headline"] != outputs[1]["headline"]
        assert outputs[0]["theme"] != outputs[1]["theme"]
        assert client.get("/api/studio").json()["revision"] == 0
