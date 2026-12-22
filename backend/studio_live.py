"""Exercise a real Ollama edit on a synthetic file, without executing model output."""

import ast
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app, settings

with tempfile.TemporaryDirectory() as tmp:
    settings.database_path = str(Path(tmp) / "test.db")
    with TestClient(app) as client:
        r = client.post(
            "/api/studio/propose",
            json={
                "path": "maths.py",
                "model": "qwen2.5:3b",
                "content": "def add(a, b):\n    return a - b\n",
                "task": "Fix the subtraction bug. Keep the signature and return a + b. Only this function.",
            },
        )
        r.raise_for_status()
        tree = ast.parse(r.json()["content"])
        assert any(
            isinstance(n, ast.Return)
            and isinstance(n.value, ast.BinOp)
            and isinstance(n.value.op, ast.Add)
            for n in ast.walk(tree)
        )
        assert client.get("/api/studio").json()["revision"] == 0
        print(
            "Qwen proposed an addition, parsed successfully and left the workspace unchanged."
        )
