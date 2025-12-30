import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Tuple

import aiohttp


class OpenRouterChunk:
    def __init__(self, text: str):
        self.text = text


class OpenRouterResponseStream:
    def __init__(self, text: str, usage_metadata: dict):
        self._text = text
        self.usage_metadata = usage_metadata or {}

    def __aiter__(self):
        async def _gen():
            if self._text:
                yield OpenRouterChunk(self._text)

        return _gen()


class OpenRouterError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"OpenRouter request failed: {status}")
        self.status = status
        self.body = body


def _classify_openrouter_error(status: int, body: str) -> str:
    text = (body or "").lower()
    if status == 429 or "rate limit" in text or "too many requests" in text:
        return "rate_limit"
    if status == 402 or "quota" in text or "insufficient" in text:
        return "quota"
    if status in {503, 504} or "overloaded" in text or "temporarily" in text:
        return "overloaded"
    if status == 400 and ("context" in text or "maximum" in text or "token" in text):
        return "context_limit"
    if status == 401 or "unauthorized" in text or "invalid api key" in text:
        return "auth"
    return "unknown"


def classify_openrouter_error(status: int, body: str) -> str:
    return _classify_openrouter_error(status, body)


class FreeModelsExhausted(OpenRouterError):
    def __init__(self):
        super().__init__(429, "FREE_MODELS_EXHAUSTED")


class OpenRouterChatSession:
    def __init__(self, service, history: list):
        self._service = service
        self._history = history or []

    async def send_message_async(self, prompt: str, stream: bool = True):
        text, usage = await self._service._request(prompt, self._history, model_name=None)
        return OpenRouterResponseStream(text=text, usage_metadata=usage)


class OpenRouterMultiModelChatSession:
    def __init__(self, service, history: list):
        self._service = service
        self._history = history or []

    async def send_message_async(self, prompt: str, stream: bool = True):
        text, usage = await self._service._request_with_fallback(prompt, self._history)
        return OpenRouterResponseStream(text=text, usage_metadata=usage)


class OpenRouterService:
    def __init__(
        self,
        api_key: str,
        model_name: str,
        base_url: str,
        input_price_per_mil: float = 0.0,
        output_price_per_mil: float = 0.0,
        http_referer: str | None = None,
        app_title: str | None = None,
    ):
        self._api_key = api_key
        self._model_name = model_name
        self._base_url = base_url.rstrip("/")
        self._input_price_per_mil = input_price_per_mil
        self._output_price_per_mil = output_price_per_mil
        self._http_referer = http_referer
        self._app_title = app_title
        self._session: aiohttp.ClientSession | None = None

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def provider_name(self) -> str:
        return "openrouter"

    def is_ready(self) -> bool:
        return bool(self._api_key and self._model_name)

    def start_chat(self, history: list):
        if not self.is_ready():
            return None
        return OpenRouterChatSession(self, history)

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    def _build_headers(self) -> dict:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        if self._http_referer:
            headers["HTTP-Referer"] = self._http_referer
        if self._app_title:
            headers["X-Title"] = self._app_title
        return headers

    def _normalize_history(self, history: list) -> list:
        messages = []
        for item in history or []:
            role = item.get("role")
            if role == "model":
                role = "assistant"
            parts = item.get("parts") or []
            content = "\n".join(str(p) for p in parts if p is not None)
            if role and content:
                messages.append({"role": role, "content": content})
        return messages

    async def _request(self, prompt: str, history: list, model_name: str | None) -> tuple[str, dict]:
        if self._session is None:
            self._session = aiohttp.ClientSession()

        messages = self._normalize_history(history)
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model_name or self._model_name,
            "messages": messages,
            "stream": False,
        }

        url = f"{self._base_url}/chat/completions"
        async with self._session.post(url, json=payload, headers=self._build_headers()) as resp:
            if resp.status != 200:
                text = await resp.text()
                reason = _classify_openrouter_error(resp.status, text)
                logging.error(
                    "OpenRouter error: status=%s reason=%s model=%s body=%s",
                    resp.status,
                    reason,
                    model_name or self._model_name,
                    text,
                )
                raise OpenRouterError(resp.status, text)
            data = await resp.json()

        choices = data.get("choices") or []
        message = choices[0].get("message") if choices else None
        text = message.get("content") if message else ""
        usage = data.get("usage") or {}
        usage["_provider"] = "openrouter"
        usage["_model"] = model_name or self._model_name
        usage["_billing"] = "free" if (model_name or self._model_name).endswith(":free") else "paid"
        return text or "", usage

    def compute_usage(self, usage_metadata) -> Tuple[int, int, float]:
        prompt_tokens = int(usage_metadata.get("prompt_tokens", 0))
        completion_tokens = int(usage_metadata.get("completion_tokens", 0))
        cost = (
            (prompt_tokens / 1_000_000 * self._input_price_per_mil)
            + (completion_tokens / 1_000_000 * self._output_price_per_mil)
        )
        return prompt_tokens, completion_tokens, cost


class OpenRouterRouterService(OpenRouterService):
    def __init__(
        self,
        *args,
        fallback_models: list[str] | None = None,
        max_tries: int = 5,
        stats_store=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._fallback_models = fallback_models or []
        self._blocked_until: dict[str, datetime] = {}
        self._last_success_model: str | None = None
        self._max_tries = max(1, int(max_tries))
        self._stats = stats_store

    def start_chat(self, history: list):
        if not self.is_ready():
            return None
        return OpenRouterMultiModelChatSession(self, history)

    def _reset_if_new_day(self) -> None:
        now = datetime.now(timezone.utc)
        for model, until in list(self._blocked_until.items()):
            if now >= until:
                self._blocked_until.pop(model, None)

    def _mark_blocked_until_next_day(self, model_name: str) -> None:
        now = datetime.now(timezone.utc)
        next_day = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        self._blocked_until[model_name] = next_day

    def _is_blocked(self, model_name: str) -> bool:
        until = self._blocked_until.get(model_name)
        if not until:
            return False
        return datetime.now(timezone.utc) < until

    async def _select_models(self) -> list[str]:
        self._reset_if_new_day()
        models = [self._model_name] + self._fallback_models
        models = [m for m in models if m and not self._is_blocked(m)]
        if not models:
            return []
        # Prefer by score when stats exist; otherwise shuffle with last-success bias.
        if self._stats:
            stats_map = await self._stats.get_stats(models)
            scored = []
            for model in models:
                stats = stats_map.get(model, {})
                success = int(stats.get("success", 0) or 0)
                fail = int(stats.get("fail", 0) or 0)
                total = success + fail
                success_rate = success / total if total else 0.5
                avg_latency = float(stats.get("avg_latency_ms", 0) or 0)
                fail_streak = int(stats.get("fail_streak", 0) or 0)
                score = (success_rate * 100) - (avg_latency / 100) - (fail_streak * 10)
                if model == self._last_success_model:
                    score += 15
                scored.append((score, model))
            scored.sort(reverse=True, key=lambda x: x[0])
            ordered = [m for _, m in scored]
        else:
            ordered = []
            if self._last_success_model in models:
                ordered.append(self._last_success_model)
            rest = [m for m in models if m != self._last_success_model]
            ordered.extend(rest)

        selected = ordered[: self._max_tries]
        logging.debug("OpenRouter model order: %s", selected)
        return selected

    async def _request_with_fallback(self, prompt: str, history: list) -> tuple[str, dict]:
        last_error = None
        models = await self._select_models()
        total = len(models)
        for idx, model_name in enumerate(models, start=1):
            try:
                start = time.monotonic()
                text, usage = await self._request(prompt, history, model_name=model_name)
                latency_ms = int((time.monotonic() - start) * 1000)
                self._last_success_model = model_name
                if self._stats:
                    await self._stats.record_success(model_name, latency_ms)
                logging.info(
                    "OpenRouter model success: %s latency_ms=%s attempt=%s/%s",
                    model_name,
                    latency_ms,
                    idx,
                    total,
                )
                return text, usage
            except OpenRouterError as e:
                last_error = e
                reason = _classify_openrouter_error(e.status, e.body)
                logging.warning(
                    "OpenRouter model отказ: model=%s status=%s reason=%s attempt=%s/%s",
                    model_name,
                    e.status,
                    reason,
                    idx,
                    total,
                )
                if self._stats:
                    await self._stats.record_failure(model_name, e.status)
                if e.status in {402, 429, 503, 504}:
                    self._mark_blocked_until_next_day(model_name)
                    logging.warning("OpenRouter model blocked until next day: %s status=%s", model_name, e.status)
                    continue
                raise
        if last_error:
            logging.warning("OpenRouter free models exhausted: attempts=%s last_status=%s", total, last_error.status)
            raise FreeModelsExhausted()
        raise FreeModelsExhausted()

    async def refresh_free_models(self) -> list[str]:
        if self._session is None:
            self._session = aiohttp.ClientSession()

        url = f"{self._base_url}/models"
        async with self._session.get(url, headers=self._build_headers()) as resp:
            if resp.status != 200:
                text = await resp.text()
                logging.warning("OpenRouter models refresh failed: status=%s body=%s", resp.status, text)
                return []
            data = await resp.json()

        models = data.get("data") or []
        free_ids = sorted({m.get("id") for m in models if (m.get("id") or "").endswith(":free")})
        free_ids = [m for m in free_ids if m]
        if not free_ids:
            return []

        # Keep current primary if still available; otherwise pick first.
        if self._model_name not in free_ids:
            self._model_name = free_ids[0]

        self._fallback_models = [m for m in free_ids if m != self._model_name]
        logging.info("OpenRouter free models refreshed: count=%s primary=%s", len(free_ids), self._model_name)
        return free_ids
