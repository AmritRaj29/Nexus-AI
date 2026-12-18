import httpx
from app.config import settings
from app.providers.base import AIProvider

class OllamaProvider(AIProvider):
    async def reply(self, messages: list[dict], system_prompt: str = "", model: str | None = None) -> str:
        items = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + messages
        async with httpx.AsyncClient(trust_env=False, timeout=240) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={"model": model or settings.ollama_model, "messages": items, "stream": False},
            )
            response.raise_for_status()
            return response.json()["message"]["content"]

    async def list_models(self) -> list[dict]:
        async with httpx.AsyncClient(trust_env=False, timeout=10) as client:
            response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])
