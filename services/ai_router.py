import logging

from services.openrouter import OpenRouterError, FreeModelsExhausted


class RouterResponseStream:
    def __init__(self, stream, provider: str, model_name: str | None = None, billing: str | None = None):
        self._stream = stream
        self.usage_metadata = stream.usage_metadata
        # mark provider for compute_usage routing
        if isinstance(self.usage_metadata, dict):
            self.usage_metadata["_provider"] = provider
            if model_name and "_model" not in self.usage_metadata:
                self.usage_metadata["_model"] = model_name
            if billing and "_billing" not in self.usage_metadata:
                self.usage_metadata["_billing"] = billing
        else:
            setattr(self.usage_metadata, "_provider", provider)
            if model_name and not hasattr(self.usage_metadata, "_model"):
                setattr(self.usage_metadata, "_model", model_name)
            if billing and not hasattr(self.usage_metadata, "_billing"):
                setattr(self.usage_metadata, "_billing", billing)

    def __aiter__(self):
        return self._stream.__aiter__()


class FreeThenPaidService:
    def __init__(self, free_service, paid_service):
        self._free = free_service
        self._paid = paid_service
        self._last_provider = None

    @property
    def model_name(self) -> str:
        if self._last_provider == "paid":
            return getattr(self._paid, "model_name", "paid")
        return getattr(self._free, "model_name", "free")

    @property
    def provider_name(self) -> str:
        return "router"

    def get_last_provider(self) -> str | None:
        return self._last_provider

    def is_ready(self) -> bool:
        return bool(self._free and self._paid and self._free.is_ready() and self._paid.is_ready())

    def start_chat(self, history: list):
        if not self.is_ready():
            return None
        return FreeThenPaidChatSession(self, history)

    def compute_usage(self, usage_metadata):
        provider = None
        if isinstance(usage_metadata, dict):
            provider = usage_metadata.get("_provider")
        else:
            provider = getattr(usage_metadata, "_provider", None)
        if provider == "paid":
            return self._paid.compute_usage(usage_metadata)
        return self._free.compute_usage(usage_metadata)


class FreeThenPaidChatSession:
    def __init__(self, router: FreeThenPaidService, history: list):
        self._router = router
        self._history = history or []

    async def send_message_async(self, prompt: str, stream: bool = True):
        # Try free first
        free_session = self._router._free.start_chat(self._history)
        try:
            stream = await free_session.send_message_async(prompt, stream=True)
            self._router._last_provider = "free"
            return RouterResponseStream(stream, provider="free", model_name=self._router._free.model_name, billing="free")
        except (FreeModelsExhausted, OpenRouterError) as e:
            logging.warning("Free OpenRouter exhausted or failed, falling back to paid: %s", e)

        paid_session = self._router._paid.start_chat(self._history)
        stream = await paid_session.send_message_async(prompt, stream=True)
        self._router._last_provider = "paid"
        return RouterResponseStream(stream, provider="paid", model_name=self._router._paid.model_name, billing="paid")
