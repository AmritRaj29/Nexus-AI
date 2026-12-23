"""Opt-in local PostgreSQL for the Windows desktop workspace."""

import os, secrets, subprocess, time
from pathlib import Path
from dotenv import dotenv_values, set_key
import psycopg


def setup():
    os.chdir(Path(__file__).parent)
    env = dotenv_values(".env")
    if env.get("NEXUS_DATABASE_URL") or os.getenv("NEXUS_DATABASE_URL"):
        raise SystemExit(
            "Directory already configured. Start Docker Desktop and restart NEXUS."
        )
    subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, check=True)
    password = env.get("NEXUS_LOCAL_PG_PASSWORD") or secrets.token_urlsafe(32)
    set_key(".env", "NEXUS_LOCAL_PG_PASSWORD", password)
    name = "nexus-directory"
    if subprocess.run(
        ["docker", "container", "inspect", name], capture_output=True
    ).returncode:
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                name,
                "--restart",
                "unless-stopped",
                "-p",
                "127.0.0.1:55432:5432",
                "-v",
                "nexus-people:/var/lib/postgresql/data",
                "-e",
                "POSTGRES_PASSWORD",
                "-e",
                "POSTGRES_DB=nexus",
                "postgres:16",
            ],
            env=dict(os.environ, POSTGRES_PASSWORD=password),
            check=True,
        )
    else:
        subprocess.run(["docker", "start", name], check=True)
    url = f"postgresql://postgres:{password}@127.0.0.1:55432/nexus"
    for _ in range(30):
        try:
            with psycopg.connect(url, connect_timeout=2) as db:
                db.execute("SELECT 1")
            set_key(".env", "NEXUS_DATABASE_URL", url)
            print("PostgreSQL connected. Restart NEXUS and open User database.")
            return
        except psycopg.Error:
            time.sleep(1)
    raise SystemExit(
        "Could not connect. Check Docker Desktop, port 55432 and existing volume credentials."
    )


if __name__ == "__main__":
    try:
        setup()
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit(
            "Setup failed. Start Docker Desktop with Linux containers and retry."
        )
