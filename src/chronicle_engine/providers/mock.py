from chronicle_engine.providers.base import ModelProvider, ProviderResult
from chronicle_engine.schemas import ChatMessage


class MockProvider(ModelProvider):
    id = "mock"

    async def generate(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
    ) -> ProviderResult:
        last_user = next(
            (message.content for message in reversed(messages) if message.role == "user"),
            "",
        )
        text = (
            "Chronicle Engine is online. "
            f"Mock DM received: {last_user}"
            if last_user
            else "Chronicle Engine is online."
        )
        return ProviderResult(text=text, model=model)
