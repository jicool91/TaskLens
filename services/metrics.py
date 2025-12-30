from __future__ import annotations

from dataclasses import dataclass

from utils.logging_utils import log_ai_success


@dataclass(frozen=True)
class UsageStats:
    prompt_tokens: int
    completion_tokens: int
    cost: float
    provider: str
    model: str
    is_free: bool


class MetricsService:
    def __init__(self, repo):
        self._repo = repo

    def record_ai_success(
        self,
        *,
        usage,
        ai_service,
        context_label: str,
        command_label: str,
        reply_message,
        user_id: int,
        elapsed_ms: int,
        response_chars: int,
    ) -> UsageStats:
        provider = self._resolve_provider(usage, ai_service)
        prompt_tokens, completion_tokens, cost = ai_service.compute_usage(usage)
        model_name, is_free = self._resolve_model_and_billing(usage, ai_service, provider)

        self._repo.update_token_usage(prompt_tokens, completion_tokens, cost, is_free=is_free)
        self._repo.update_request_stats(is_free=is_free, provider=provider)

        log_ai_success({
            "event": "ai_response_ok",
            "context": context_label,
            "command": command_label,
            "provider": provider or "unknown",
            "model": model_name,
            "chat_id": reply_message.chat.id,
            "user_id": user_id,
            "message_id": reply_message.message_id,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": round(cost, 6),
            "response_chars": response_chars,
            "elapsed_ms": elapsed_ms,
        })

        return UsageStats(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost=cost,
            provider=provider,
            model=model_name,
            is_free=is_free,
        )

    def _resolve_provider(self, usage, ai_service) -> str | None:
        provider = None
        if isinstance(usage, dict):
            provider = usage.get("_provider")
        else:
            provider = getattr(usage, "_provider", None)
        if not provider and hasattr(ai_service, "get_last_provider"):
            provider = ai_service.get_last_provider()
        if not provider and hasattr(ai_service, "provider_name"):
            provider = ai_service.provider_name
        if provider == "free":
            provider = "openrouter"
        elif provider == "paid":
            provider = "gemini"
        return provider

    def _resolve_model_and_billing(self, usage, ai_service, provider: str | None) -> tuple[str, bool]:
        model_name = None
        is_free = False
        if isinstance(usage, dict):
            model_name = usage.get("_model")
            is_free = usage.get("_billing") == "free"
        if not model_name:
            model_name = ai_service.model_name
        if not is_free and provider == "openrouter" and model_name and model_name.endswith(":free"):
            is_free = True
        return model_name, is_free
