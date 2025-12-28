import json
import logging
from typing import Dict, List

try:
    import redis.asyncio as redis
except Exception:  # pragma: no cover - optional dependency at runtime
    redis = None


class ContextStore:
    def __init__(self, max_length: int, ttl_seconds: int, redis_url: str | None):
        self._max_length = max_length
        self._ttl_seconds = ttl_seconds
        self._redis_url = redis_url
        self._redis = None
        self._memory: Dict[int, List[dict]] = {}

        if redis_url and redis is None:
            logging.warning("REDIS_URL is set but redis package is unavailable; using in-memory context.")

    def _key(self, chat_id: int) -> str:
        return f"chat:{chat_id}:history"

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

    async def get_history(self, chat_id: int) -> List[dict]:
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

    async def append(self, chat_id: int, role: str, text: str) -> None:
        message = {"role": role, "parts": [text]}

        client = await self._get_redis()
        if client is None:
            history = self._memory.get(chat_id, [])
            history.append(message)
            if len(history) > self._max_length:
                history = history[-self._max_length :]
            self._memory[chat_id] = history
            return

        try:
            history = await self.get_history(chat_id)
            history.append(message)
            if len(history) > self._max_length:
                history = history[-self._max_length :]
            await client.setex(self._key(chat_id), self._ttl_seconds, json.dumps(history))
        except Exception as e:
            logging.warning(f"Redis append failed; falling back to memory. Error: {e}")
            history = self._memory.get(chat_id, [])
            history.append(message)
            if len(history) > self._max_length:
                history = history[-self._max_length :]
            self._memory[chat_id] = history

    async def clear(self, chat_id: int) -> None:
        client = await self._get_redis()
        if client is None:
            self._memory.pop(chat_id, None)
            return
        try:
            await client.delete(self._key(chat_id))
        except Exception as e:
            logging.warning(f"Redis clear failed; falling back to memory. Error: {e}")
            self._memory.pop(chat_id, None)
