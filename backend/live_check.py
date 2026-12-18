"""Opt-in integration checks. Uses only a public query and synthetic image."""

import sys, tempfile, json, base64, io
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app, settings
from app.context import search
from app.vision import DEFAULT
from PIL import Image


def events(response):
    response.raise_for_status()
    for line in response.iter_lines():
        if line:
            item = json.loads(line)
            assert "error" not in item, item
            yield item


def check_web():
    for engine in ("duckduckgo", "brave", "wikipedia"):
        try:
            results = search("Python (programming language)", engine)
            if results:
                print(engine, results[0][0])
                return
        except Exception as e:
            print(engine, type(e).__name__)
    raise RuntimeError("All search providers failed")


def check_vision(client):
    with client.stream(
        "POST", "/api/vision/install", headers={"X-Nexus-Install": DEFAULT}
    ) as r:
        for state in events(r):
            pass
        assert state.get("installed") == DEFAULT
    image = io.BytesIO()
    Image.new("RGB", (384, 384), (240, 0, 0)).save(image, "PNG")
    payload = dict(
        model="qwen2.5:3b",
        question="What color is the image? Reply with one English word.",
        name="test.png",
        file=base64.b64encode(image.getvalue()).decode(),
    )
    with client.stream("POST", "/api/stream", json=payload) as r:
        items = list(events(r))
    answer = "".join(x.get("delta", "") for x in items)
    print(items[-1], answer[:80])
    assert DEFAULT in items[-1]["question"] and "red" in answer.lower().strip(" .!\n*").split()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        settings.database_path = str(Path(tmp) / "test.db")
        with TestClient(app) as client:
            if sys.argv[1] == "web":
                check_web()
            else:
                check_vision(client)
