"""Live search-to-citation check with a fixed model reply and a public query."""

from unittest.mock import patch
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app, settings


async def reply(model, messages):
    assert "Headline only" in messages[-1]["content"]
    yield "Headline [1]"


with tempfile.TemporaryDirectory() as tmp:
    settings.database_path = str(Path(tmp) / "test.db")
    with TestClient(app) as client, patch("app.workspace.tokens", reply):
        response = client.post(
            "/api/stream", json=dict(question="India news", model="test", web=True)
        )
        print(response.text[:480])
        assert "news.google.com" in response.text and '"cid":' in response.text
