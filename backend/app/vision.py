"""Local-only vision selection and explicit, fixed-model download."""

import asyncio
import json
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, HTTPException, Header
from fastapi.responses import StreamingResponse
from app.config import settings

router = APIRouter()
DEFAULT = "gemma3:4b"
pull_lock = asyncio.Lock()


def local_url():
    base = settings.ollama_base_url.rstrip("/")
    if settings.ai_provider.lower() != "ollama" or urlsplit(base).hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise HTTPException(400, "Image analysis requires local Ollama on this device.")
    return base


CHECK_SECONDS = 12


async def choose(preferred):
    try:
        return await asyncio.wait_for(_inspect(preferred), timeout=CHECK_SECONDS)
    except asyncio.TimeoutError:
        raise HTTPException(504, "Vision check timed out. Check Ollama and retry.")


async def _inspect(preferred):
    base = local_url()
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            tags = await client.get(base + "/api/tags")
            tags.raise_for_status()
            installed = [
                x["name"] for x in tags.json()["models"] if not x.get("remote_host")
            ]
            failed = False
            for name in dict.fromkeys([preferred, DEFAULT, *installed]):
                if name not in installed or name.endswith(("-cloud", ":cloud")):
                    continue
                try:
                    info = await client.post(base + "/api/show", json={"model": name})
                    info.raise_for_status()
                    data = info.json()
                    if not data.get("remote_host") and "vision" in data.get(
                        "capabilities", []
                    ):
                        return name
                except (httpx.HTTPError, ValueError):
                    failed = True
            if failed:
                raise HTTPException(
                    503,
                    "Ollama could not inspect an installed model. Refresh models and retry.",
                )
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "Cannot reach local Ollama. Start Ollama and retry.")
    return None


@router.get("/api/vision")
async def status(model: str = ""):
    return {"model": await choose(model)}


def line(**data):
    return json.dumps(data) + "\n"


@router.post("/api/vision/install")
async def install(x_nexus_install: str = Header(default="")):
    if x_nexus_install != DEFAULT:
        raise HTTPException(400, "Confirm the model download in NEXUS.")
    base = local_url()
    if pull_lock.locked():
        raise HTTPException(409, "A vision download is already running.")

    async def run():
        async with pull_lock:
            try:
                async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
                    async with client.stream(
                        "POST",
                        base + "/api/pull",
                        json={"model": DEFAULT, "stream": True},
                    ) as response:
                        response.raise_for_status()
                        async for chunk in response.aiter_lines():
                            if not chunk:
                                continue
                            data = json.loads(chunk)
                            if data.get("error"):
                                yield line(error="Ollama: " + str(data["error"])[:200])
                                return
                            if data.get("status") == "success":
                                if await choose(DEFAULT) == DEFAULT:
                                    yield line(installed=DEFAULT)
                                    return
                                break
                            total = data.get("total")
                            pct = (
                                f" {int(100*(data.get('completed') or 0)/total)}%"
                                if total
                                else ""
                            )
                            yield line(
                                status=str(data.get("status", "Downloading")) + pct,
                                completed=data.get("completed") or 0,
                                total=total,
                                digest=data.get("digest"),
                            )
            except httpx.ReadTimeout:
                yield line(error="Ollama stopped responding. Check your network and retry the download.")
                return
            except (httpx.HTTPError, HTTPException, ValueError):
                pass
            yield line(
                error="Vision download incomplete. Check Ollama, free disk space and internet, then retry."
            )

    return StreamingResponse(run(), media_type="application/x-ndjson")
