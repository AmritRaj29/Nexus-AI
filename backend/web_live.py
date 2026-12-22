"""Real local model and browser, no customer keys or shared user data."""

from fastapi.testclient import TestClient
import tempfile
from pathlib import Path
from app.main import app, settings

with tempfile.TemporaryDirectory() as tmp:
    settings.database_path = str(Path(tmp) / "test.db")
    with TestClient(app) as client:
        r = client.post(
            "/api/studio/generate",
            json=dict(
                model="qwen2.5:3b",
                task="Create a compact orange and ink interactive tally counter named Tempo. A prominent h1 Tempo, live numeric score starting at 0 and a big Add button to increment it using JS. No navigation. Use responsive typography, a subtle hover transition and high contrast.",
            ),
        )
        if r.status_code != 200:
            raise RuntimeError(r.json()["detail"])
        d = r.json()
        print(
            "Widths",
            d["widths"],
            "clicks",
            d["clicks"],
            "attempts",
            d["attempts"],
            "issues",
            d["issues"],
        )
        assert "tempo" in d["files"]["index.html"].lower()
        assert d["clicks"] == 3 and len(d["images"]) == 3 and not d["issues"]
