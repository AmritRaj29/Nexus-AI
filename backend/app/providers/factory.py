from app.config import settings
from app.providers.openai_compatible import OpenAICompatibleProvider
from app.providers.ollama import OllamaProvider

def get_provider(provider_name: str | None = None):
    name = (provider_name or settings.ai_provider).lower()
    if name == "ollama":
        return OllamaProvider()
    if name in {"openai", "openai-compatible"}:
        return OpenAICompatibleProvider()
    raise RuntimeError(f"Unsupported AI_PROVIDER: {name}")
