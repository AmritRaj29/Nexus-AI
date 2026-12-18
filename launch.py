"""Windows entry point. All application traffic stays on loopback by default."""

import json, os, shutil, socket, subprocess, sys, time, webbrowser
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parent
BACK = ROOT / "backend"
LOCAL = "http://127.0.0.1:11434"
opener = build_opener(ProxyHandler({}))


def models():
    try:
        with opener.open(LOCAL + "/api/tags", timeout=2) as r:
            return [item["name"] for item in json.load(r)["models"]]
    except OSError:
        return None


def setup_model(name):
    os.environ["OLLAMA_HOST"] = LOCAL

    def find():
        target = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
        return str(target) if target.exists() else shutil.which("ollama")

    installed = models()
    if installed is not None and name in installed:
        return
    if not find():
        print("Installing Ollama via WinGet...", flush=True)
        if shutil.which("winget"):
            subprocess.run(
                [
                    "winget",
                    "install",
                    "-e",
                    "--id",
                    "Ollama.Ollama",
                    "--source",
                    "winget",
                ]
            )
    exe = find()
    if not exe:
        raise SystemExit(
            "Install Ollama from https://ollama.com/download/windows and reopen START-NEXUS.cmd"
        )
    if models() is None:
        service = subprocess.Popen([exe, "serve"])
        for _ in range(45):
            if models() is not None:
                break
            time.sleep(1)
        else:
            raise SystemExit("Open Ollama from Start and try again.")
    if name not in (models() or []):
        print("Downloading", name, flush=True)
        subprocess.run([exe, "pull", name], check=True)
    if name not in (models() or []):
        raise SystemExit("Model missing. Check Ollama and retry.")


def backup_history(path):
    """Snapshot the v0.2 database once, before the workspace adds tables."""
    import sqlite3
    from contextlib import closing

    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    backup = path.with_name(path.name + ".before-0.3")
    if not path.is_file() or backup.exists():
        return
    with closing(sqlite3.connect(path)) as db:
        if db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='preferences'"
        ).fetchone():
            return
        temp = backup.with_suffix(".tmp-03")
        with closing(sqlite3.connect(temp)) as target:
            db.backup(target)
        temp.replace(backup)
        print("Saved chat backup:", backup)


def main():
    os.chdir(BACK)
    sys.path.insert(0, str(BACK))
    req = Path("requirements.txt")
    stamp = Path(".venv/nexus-ready")
    if not stamp.exists() or stamp.read_bytes() != req.read_bytes():
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", str(req)], check=True
        )
        subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
        stamp.write_bytes(req.read_bytes())
    from app.config import settings
    import uvicorn

    if settings.ai_provider.lower() == "ollama" and settings.ollama_base_url.rstrip(
        "/"
    ) in (LOCAL, "http://localhost:11434"):
        setup_model(settings.ollama_model)
    backup_history(settings.database_path)
    from app.main import app

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        print("Open", url, "  |  Ctrl+C to stop NEXUS", flush=True)
        import threading

        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1")).run(sockets=[sock])


if __name__ == "__main__":
    main()
