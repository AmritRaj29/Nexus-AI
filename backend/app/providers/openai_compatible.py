import httpx
from app.config import settings
from app.providers.base import AIProvider

class OpenAICompatibleProvider(AIProvider):
    async def reply(self, messages: list[dict], system_prompt: str = "", model: str | None = None) -> str:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is missing. Use AI_PROVIDER=ollama for local mode.")
        items = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + messages
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={"model": model or settings.openai_model, "messages": items, "temperature": 0.7},
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
