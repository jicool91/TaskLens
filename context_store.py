import json
import logging
from typing import Dict, List

try:
    import redis.asyncio as redis
except Exception:  # pragma: no cover - optional dependency at runtime
    redis = None


class ContextStore:
    def __init__(self, max_length: int, ttl_seconds: int, redis_url: str | None, summary_max_chars: int = 2000):
        self._max_length = max_length
        self._ttl_seconds = ttl_seconds
        self._summary_max_chars = max(200, int(summary_max_chars))
        self._redis_url = redis_url
        self._redis = None
        self._memory: Dict[int, List[dict]] = {}
        self._summary: Dict[int, str] = {}

        if redis_url and redis is None:
            logging.warning("REDIS_URL is set but redis package is unavailable; using in-memory context.")

    def _key(self, chat_id: int) -> str:
        return f"chat:{chat_id}:history"

    def _summary_key(self, chat_id: int) -> str:
        return f"chat:{chat_id}:summary"

    async def _get_redis(self):
        if not self._redis_url or redis is None:
            return None
        if self._redis is None:
            self._redis = redis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.close()
            except Exception as e:
                logging.warning(f"Redis close failed: {e}")
            self._redis = None

    async def _get_raw_history(self, chat_id: int) -> List[dict]:
        client = await self._get_redis()
        if client is None:
            return list(self._memory.get(chat_id, []))

        try:
            raw = await client.get(self._key(chat_id))
            if not raw:
                return []
            data = json.loads(raw)
            if isinstance(data, list):
                return data
        except Exception as e:
            logging.warning(f"Redis get_history failed; falling back to memory. Error: {e}")
        return list(self._memory.get(chat_id, []))

    async def _get_summary(self, chat_id: int) -> str | None:
        client = await self._get_redis()
        if client is None:
            return self._summary.get(chat_id)
        try:
            return await client.get(self._summary_key(chat_id))
        except Exception as e:
            logging.warning(f"Redis get_summary failed; falling back to memory. Error: {e}")
            return self._summary.get(chat_id)

    async def get_history(self, chat_id: int) -> List[dict]:
        history = await self._get_raw_history(chat_id)
        summary = await self._get_summary(chat_id)
        if summary:
            history = [{"role": "model", "parts": [f"Summary of previous messages:\n{summary}"]}] + history
        return history

    def _summarize_messages(self, messages: List[dict], max_chars: int = 1000) -> str:
        chunks = []
        for msg in messages:
            role = msg.get("role") or "user"
            parts = msg.get("parts") or []
            text = " ".join(str(p) for p in parts if p is not None)
            if text:
                chunks.append(f"{role}: {text}")
        summary = "\n".join(chunks)
        if len(summary) > max_chars:
            return summary[:max_chars].rstrip() + "…"
        return summary

    def _merge_summary(self, existing: str, addition: str) -> str:
        if not addition:
            return existing
        combined = (existing + "\n" + addition).strip() if existing else addition
        if len(combined) > self._summary_max_chars:
            return combined[-self._summary_max_chars:].lstrip()
        return combined

    async def _store_summary(self, chat_id: int, summary: str) -> None:
        client = await self._get_redis()
        if client is None:
            self._summary[chat_id] = summary
            return
        try:
            await client.setex(self._summary_key(chat_id), self._ttl_seconds, summary)
        except Exception as e:
            logging.warning(f"Redis set_summary failed; falling back to memory. Error: {e}")
            self._summary[chat_id] = summary

    async def append(self, chat_id: int, role: str, text: str) -> None:
        message = {"role": role, "parts": [text]}

        client = await self._get_redis()
        if client is None:
            history = self._memory.get(chat_id, [])
            history.append(message)
            if len(history) > self._max_length:
                removed = history[:-self._max_length]
                history = history[-self._max_length :]
                summary = self._summarize_messages(removed)
                if summary:
                    existing = self._summary.get(chat_id) or ""
                    self._summary[chat_id] = self._merge_summary(existing, summary)
            self._memory[chat_id] = history
            return

        try:
            history = await self._get_raw_history(chat_id)
            history.append(message)
            if len(history) > self._max_length:
                removed = history[:-self._max_length]
                history = history[-self._max_length :]
                summary = self._summarize_messages(removed)
                if summary:
                    existing = await self._get_summary(chat_id) or ""
                    await self._store_summary(chat_id, self._merge_summary(existing, summary))
            await client.setex(self._key(chat_id), self._ttl_seconds, json.dumps(history))
        except Exception as e:
            logging.warning(f"Redis append failed; falling back to memory. Error: {e}")
            history = self._memory.get(chat_id, [])
            history.append(message)
            if len(history) > self._max_length:
                removed = history[:-self._max_length]
                history = history[-self._max_length :]
                summary = self._summarize_messages(removed)
                if summary:
                    existing = self._summary.get(chat_id) or ""
                    self._summary[chat_id] = self._merge_summary(existing, summary)
            self._memory[chat_id] = history

    async def clear(self, chat_id: int) -> None:
        client = await self._get_redis()
        if client is None:
            self._memory.pop(chat_id, None)
            self._summary.pop(chat_id, None)
            return
        try:
            await client.delete(self._key(chat_id))
            await client.delete(self._summary_key(chat_id))
        except Exception as e:
            logging.warning(f"Redis clear failed; falling back to memory. Error: {e}")
            self._memory.pop(chat_id, None)
            self._summary.pop(chat_id, None)
