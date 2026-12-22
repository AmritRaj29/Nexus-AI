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
MODELS = ENDPOINT.rsplit("/", 1)[0] + "/models"
FLASH = (
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
)
TEXT = {
    "Google · " + name: name
    for name in ("gemini-helium", "gemini-4-neon", "gemini-4-carbon", *FLASH)
}
VIDEO = "gemini-omni-1.2-flash"
video_lock = asyncio.Lock()


def is_google(model):
    return model in TEXT


def checked(r):
    if r.is_success:
        return r.json()
    try:
        error = r.json()["error"]
        message = str(error.get("message", "")).lower()
        reasons = [
            d.get("reason") for d in error.get("details", []) if isinstance(d, dict)
        ]
    except (ValueError, KeyError, AttributeError, TypeError):
        message, reasons = "", []
    code = r.status_code
    detail = "Google service error. Check usage before retrying."
    if (
        "API_KEY_INVALID" in reasons
        or "api key not valid" in message
        or "api key expired" in message
    ):
        detail = "Invalid or expired API key. Run SETUP-GEMINI.cmd and restart."
    elif "SERVICE_DISABLED" in reasons:
        detail = "Gemini API disabled for this project. Check the project in AI Studio."
    elif "location" in message or "region" in message:
        detail = "Check Gemini API availability in your region."
    elif code == 404 or ("model" in message and "not supported" in message):
        detail = "Model or API route unavailable. Refresh models and choose a listed Flash model."
    elif code == 400:
        detail = "Invalid request. Check the selected model and API format."
    elif code in (401, 403):
        detail = "Access denied. Check key restrictions and project permissions."
    elif code == 429:
        detail = "Quota or rate limit reached. Check AI Studio rate limits."
    raise HTTPException(
        code if code in (400, 401, 403, 404, 429) else 502,
        f"Gemini HTTP {code} · {detail}",
    )


def headers():
    if not settings.gemini_api_key:
        raise HTTPException(400, "Run SETUP-GEMINI.cmd, then restart NEXUS.")
    return {"x-goog-api-key": settings.gemini_api_key.get_secret_value()}


async def catalog():
    if not settings.gemini_api_key:
        return [], ""
    available = set()
    try:
        async with asyncio.timeout(6), httpx.AsyncClient(
            trust_env=False, timeout=5
        ) as client:
            params = {"pageSize": 1000}
            for _ in range(4):
                page = checked(
                    await client.get(MODELS, params=params, headers=headers())
                )
                for entry in page["models"]:
                    name = entry["name"].removeprefix("models/")
                    if "generateContent" in entry.get(
                        "supportedGenerationMethods", []
                    ) or name in ("gemini-4-carbon", "gemini-4-neon"):
                        available.add(name)
                if not page.get("nextPageToken"):
                    break
                params["pageToken"] = page["nextPageToken"]
        options = [{"id": label} for label, name in TEXT.items() if name in available]
        return options, (
            "" if options else "Google listed no compatible text models for this key."
        )
    except HTTPException as e:
        return [], e.detail
    except (
        TimeoutError,
        httpx.HTTPError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ):
        return (
            [],
            "Could not read Google's model list. Check network and refresh models.",
        )


async def generate(messages, system, name):
    contents = []
    for m in messages:
        role = "model" if m["role"] == "assistant" else "user"
        if not contents or contents[-1]["role"] != role:
            contents.append({"role": role, "parts": []})
        contents[-1]["parts"].append({"text": m["content"]})
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=300) as client:
            r = await client.post(
                f"{MODELS}/{name}:generateContent",
                headers=headers(),
                json={
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": contents,
                },
            )
            data = checked(r)
            candidate = data["candidates"][0]
            text = "".join(
                part.get("text", "")
                for part in candidate["content"]["parts"]
                if not part.get("thought")
            ).strip()
            if text:
                return text
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach Google. Check the network.") from None
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        pass
    raise HTTPException(502, "Gemini returned no usable text. Check your prompt.")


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
            data = checked(r)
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
    if TEXT[model] in (*FLASH, "gemini-helium"):
        return await generate(messages, system, TEXT[model])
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
