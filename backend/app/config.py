from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    nexus_database_url: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    brave_api_key: SecretStr | None = None
    nexus_serpapi_key: SecretStr | None = None
    ai_provider: str = "ollama"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    cors_origins: str = "http://localhost:5173"
    database_path: str = "./nexus.db"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
