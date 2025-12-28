import asyncio
import logging
import time
from typing import Dict, Iterable

try:
    import redis.asyncio as redis
except Exception:  # pragma: no cover - optional dependency at runtime
    redis = None


class ModelStatsStore:
    def __init__(self, redis_url: str | None, ttl_seconds: int = 7 * 24 * 3600):
        self._redis_url = redis_url
        self._redis = None
        self._ttl = ttl_seconds
        self._memory: Dict[str, dict] = {}
        self._lock = asyncio.Lock()

        if redis_url and redis is None:
            logging.warning("REDIS_URL is set but redis package is unavailable; using in-memory stats.")

    async def _get_redis(self):
        if not self._redis_url or redis is None:
            return None
        if self._redis is None:
            self._redis = redis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    def _key(self, model_name: str) -> str:
        return f"modelstats:{model_name}"

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.close()
            except Exception as e:
                logging.warning(f"Redis stats close failed: {e}")
            self._redis = None

    async def get_stats(self, models: Iterable[str]) -> Dict[str, dict]:
        models = list(models)
        if not models:
            return {}

        client = await self._get_redis()
        if client is None:
            async with self._lock:
                return {m: dict(self._memory.get(m, {})) for m in models}

        pipe = client.pipeline()
        for model in models:
            pipe.hgetall(self._key(model))
        results = await pipe.execute()
        return {model: (results[idx] or {}) for idx, model in enumerate(models)}

    async def record_success(self, model: str, latency_ms: int) -> None:
        now = int(time.time())
        client = await self._get_redis()
        if client is None:
            async with self._lock:
                stats = self._memory.get(model, {})
                success = int(stats.get("success", 0)) + 1
                fail = int(stats.get("fail", 0))
                avg_latency = float(stats.get("avg_latency_ms", 0) or 0)
                avg_latency = (avg_latency * 0.8) + (latency_ms * 0.2) if avg_latency else float(latency_ms)
                stats.update({
                    "success": success,
                    "fail": fail,
                    "avg_latency_ms": avg_latency,
                    "last_success_ts": now,
                    "fail_streak": 0,
                })
                self._memory[model] = stats
            return

        key = self._key(model)
        async with client.pipeline() as pipe:
            pipe.hincrby(key, "success", 1)
            pipe.hset(key, "last_success_ts", now)
            pipe.hset(key, "fail_streak", 0)
            # update avg latency (EMA)
            current = await client.hget(key, "avg_latency_ms")
            current = float(current or 0)
            avg_latency = (current * 0.8) + (latency_ms * 0.2) if current else float(latency_ms)
            pipe.hset(key, "avg_latency_ms", avg_latency)
            if self._ttl:
                pipe.expire(key, self._ttl)
            await pipe.execute()

    async def record_failure(self, model: str, status: int | None = None) -> None:
        now = int(time.time())
        client = await self._get_redis()
        if client is None:
            async with self._lock:
                stats = self._memory.get(model, {})
                fail = int(stats.get("fail", 0)) + 1
                fail_streak = int(stats.get("fail_streak", 0)) + 1
                stats.update({
                    "fail": fail,
                    "last_fail_ts": now,
                    "fail_streak": fail_streak,
                    "last_fail_status": status or 0,
                })
                self._memory[model] = stats
            return

        key = self._key(model)
        async with client.pipeline() as pipe:
            pipe.hincrby(key, "fail", 1)
            pipe.hincrby(key, "fail_streak", 1)
            pipe.hset(key, "last_fail_ts", now)
            pipe.hset(key, "last_fail_status", status or 0)
            if self._ttl:
                pipe.expire(key, self._ttl)
            await pipe.execute()
