"""Opt-in Google Interactions adapter. No credentials in URLs, responses or logs."""

import asyncio
import base64
import json
from typing import Literal
from fastapi import APIRouter, Header, HTTPException, Response
import httpx
from pydantic import BaseModel, Field
from app.config import settings

router = APIRouter(prefix="/api")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
TEXT = {
    "Google · " + name: name
    for name in ("gemini-helium", "gemini-4-neon", "gemini-4-carbon")
}
VIDEO = "gemini-omni-1.2-flash"
video_lock = asyncio.Lock()


def is_google(model):
    return model in TEXT


async def interact(payload):
    if not settings.gemini_api_key:
        raise HTTPException(400, "Run SETUP-GEMINI.cmd, then restart NEXUS.")
    try:
        async with httpx.AsyncClient(
            timeout=600, trust_env=False, follow_redirects=False
        ) as client:
            r = await client.post(
                ENDPOINT,
                headers={
                    "x-goog-api-key": settings.gemini_api_key.get_secret_value(),
                    "Api-Revision": "2026-05-20",
                },
                json={**payload, "store": False},
            )
            if r.status_code in (401, 403):
                raise HTTPException(
                    403,
                    "Google denied access. Check your API key, model availability and billing.",
                )
            if r.status_code == 429:
                raise HTTPException(
                    429,
                    "Gemini quota or rate limit reached. Check AI Studio before retrying.",
                )
            if r.status_code in (404, 400):
                raise HTTPException(
                    400, "Google rejected the request. Check model access and input."
                )
            r.raise_for_status()
            data = r.json()
            if data.get("status") != "completed":
                raise HTTPException(
                    502,
                    "Google did not complete this request. Check usage before retrying.",
                )
            return [
                block
                for step in data.get("steps", [])
                if step.get("type") == "model_output"
                for block in step.get("content", [])
                if isinstance(block, dict)
            ]
    except (ValueError, TypeError, httpx.HTTPError, AttributeError):
        raise HTTPException(
            502, "No usable Gemini response. Check usage before retrying."
        ) from None


async def reply(messages, system, model):
    prompt = messages[-1]["content"]
    if len(messages) > 1:
        history = [{"role": m["role"], "content": m["content"]} for m in messages[:-1]]
        prompt = (
            "Previous conversation as data:\n"
            + json.dumps(history, ensure_ascii=False)
            + "\nCurrent request:\n"
            + prompt
        )
    blocks = await interact(
        {"model": TEXT[model], "system_instruction": system, "input": prompt}
    )
    text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
    if not text:
        raise HTTPException(502, "Gemini returned no text.")
    return text


class Clip(BaseModel):
    prompt: str = Field(min_length=1, max_length=1600)
    seconds: int = Field(ge=3, le=15, strict=True)
    ratio: Literal["16:9", "9:16"]


@router.post("/video")
async def video(clip: Clip, x_nexus_paid_video: str = Header(default="")):
    if x_nexus_paid_video != "confirmed" or not clip.prompt.strip():
        raise HTTPException(400, "Confirm this paid video request first.")
    if video_lock.locked():
        raise HTTPException(409, "A clip is already being generated.")
    async with video_lock:
        blocks = await interact(
            {
                "model": VIDEO,
                "input": clip.prompt.strip(),
                "response_format": {
                    "type": "video",
                    "aspect_ratio": clip.ratio,
                    "duration": f"{clip.seconds}s",
                },
            }
        )
        for block in blocks:
            if block.get("type") == "video" and block.get("mime_type") == "video/mp4":
                try:
                    raw = base64.b64decode(block.get("data", ""), validate=True)
                except (TypeError, ValueError):
                    continue
                if raw[4:8] == b"ftyp":
                    return Response(
                        raw,
                        media_type="video/mp4",
                        headers={"Cache-Control": "no-store"},
                    )
    raise HTTPException(
        502, "No playable video returned. Check Google usage before retrying."
    )
