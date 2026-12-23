from contextlib import asynccontextmanager
import httpx
from app.providers import google_ai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.config import settings
from app.database import init_db, save_turn, get_conversations, get_conversation
from app.providers.factory import get_provider
from app.plugins.registry import list_plugins, set_plugin_enabled, run_plugin


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="NEXUS AI API", version="0.6.0", lifespan=lifespan)
from app.directory import router as directory_router
app.include_router(directory_router)
from app.builder import router as builder_router
app.include_router(builder_router)
origins = [x.strip() for x in settings.cors_origins.split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    messages: list[dict] = Field(min_length=1, max_length=40)
    conversation_id: int | None = None
    model: str | None = None


class PluginToggle(BaseModel):
    enabled: bool


class PluginRun(BaseModel):
    payload: dict = Field(default_factory=dict)


@app.get("/api/health")
async def health():
    result = {
        "gemini_configured": bool(settings.gemini_api_key),
        "search_proxy": bool(settings.nexus_serpapi_key),
        "brave_direct": bool(settings.brave_api_key),
        "status": "ok",
        "app": "NEXUS AI",
        "version": "0.6.0",
        "provider": settings.ai_provider,
    }
    if settings.ai_provider.lower() == "ollama":
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=2) as client:
                r = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
                r.raise_for_status()
            result["ollama"] = "connected"
        except httpx.HTTPError:
            result["ollama"] = "not_connected"
            result["status"] = "degraded"
    return result


@app.get("/api/models")
async def models():
    extra, notice = await google_ai.catalog()
    if settings.ai_provider.lower() == "ollama":
        try:
            found = await get_provider("ollama").list_models()
            return {
                "provider": "ollama",
                "default": settings.ollama_model,
                "google_notice": notice,
                "models": [
                    {"id": m.get("name"), "size": m.get("size")}
                    for m in found
                    if not google_ai.is_google(m.get("name"))
                ]
                + extra,
            }
        except httpx.HTTPError:
            raise HTTPException(
                status_code=503,
                detail="Ollama is not running. Start Ollama and download a model.",
            )
    return {
        "provider": settings.ai_provider,
        "google_notice": notice,
        "models": [{"id": settings.openai_model}] + extra,
    }


@app.post("/api/chat")
async def chat(request: ChatRequest):
    for message in request.messages:
        if message.get("role") not in {"user", "assistant"} or not isinstance(
            message.get("content"), str
        ):
            raise HTTPException(
                status_code=422,
                detail="Messages must contain user/assistant role and text content.",
            )
    try:
        conversation_id = request.conversation_id
        if conversation_id is not None and not get_conversation(conversation_id):
            raise HTTPException(404, "Conversation not found.")
        user_message = request.messages[-1]["content"].strip()
        if request.messages[-1]["role"] != "user" or not user_message:
            raise HTTPException(422, "Please enter a question.")
        instructions = (
            "You are NEXUS AI. Be honest about limitations. Follow the requested language. "
            "Use fenced Markdown code blocks with the language name. Keep explanations outside the fence."
        )
        if "hinglish" in user_message.casefold():
            instructions += (
                " For Hinglish, mix Hindi and English in Roman script throughout the explanation. "
                "Example: Pehle hum array ko traverse karenge aur har number ko check karenge. "
                "Keep the programming syntax intact."
            )
        answer = await (
            google_ai.reply
            if google_ai.is_google(request.model)
            else get_provider().reply
        )(request.messages, instructions, request.model)
        if not isinstance(answer, str) or not answer.strip():
            raise HTTPException(502, "Empty model response. Try again.")
        conversation_id = save_turn(conversation_id, user_message, answer)
        return {
            "reply": answer,
            "provider": (
                "google" if google_ai.is_google(request.model) else settings.ai_provider
            ),
            "model": request.model,
            "conversation_id": conversation_id,
        }
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Model request failed (HTTP {exc.response.status_code}). Check the selected model.",
        )
    except (httpx.HTTPError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/conversations")
async def conversations():
    return {"conversations": get_conversations()}


@app.get("/api/conversations/{conversation_id}")
async def conversation_detail(conversation_id: int):
    result = get_conversation(conversation_id)
    if not result:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return result


@app.get("/api/plugins")
async def plugins():
    return {"plugins": list_plugins()}


@app.patch("/api/plugins/{plugin_id}")
async def toggle_plugin(plugin_id: str, request: PluginToggle):
    try:
        return {"plugin": set_plugin_enabled(plugin_id, request.enabled)}
    except KeyError:
        raise HTTPException(status_code=404, detail="Plugin not found.")


@app.post("/api/plugins/{plugin_id}/run")
async def execute_plugin(plugin_id: str, request: PluginRun):
    try:
        return {"result": run_plugin(plugin_id, request.payload)}
    except KeyError:
        raise HTTPException(status_code=404, detail="Plugin not found.")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (ValueError, SyntaxError, ZeroDivisionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


from app.workspace import router

from app.vision import router as vision_router
from app.studio import router as studio_router
from app.sites import router as site_router

from app.web_agent import router as web_agent_router
app.include_router(web_agent_router)
app.include_router(site_router)
app.include_router(google_ai.router)

app.include_router(studio_router)

app.include_router(vision_router)
app.include_router(router)

from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pathlib import Path

app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
