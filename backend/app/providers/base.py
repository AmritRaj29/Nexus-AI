from abc import ABC, abstractmethod

class AIProvider(ABC):
    @abstractmethod
    async def reply(self, messages: list[dict], system_prompt: str = "", model: str | None = None) -> str:
        raise NotImplementedError
