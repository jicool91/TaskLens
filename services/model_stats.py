import asyncio
import logging
import time
from datetime import datetime, timezone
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

    def _current_day(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _reset_fields(self) -> dict:
        return {
            "success": 0,
            "fail": 0,
            "avg_latency_ms": 0,
            "fail_streak": 0,
            "last_success_ts": 0,
            "last_fail_ts": 0,
            "last_fail_status": 0,
        }

    async def _reset_model_stats(self, client, model: str, day: str) -> None:
        key = self._key(model)
        fields = self._reset_fields()
        async with client.pipeline() as pipe:
            pipe.hset(key, mapping={"day": day, **fields})
            if self._ttl:
                pipe.expire(key, self._ttl)
            await pipe.execute()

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
        today = self._current_day()

        client = await self._get_redis()
        if client is None:
            async with self._lock:
                result = {}
                for model in models:
                    stats = dict(self._memory.get(model, {}))
                    if stats.get("day") != today:
                        stats = {"day": today, **self._reset_fields()}
                        self._memory[model] = stats
                    result[model] = dict(stats)
                return result

        pipe = client.pipeline()
        for model in models:
            pipe.hgetall(self._key(model))
        results = await pipe.execute()
        mapped = {}
        for idx, model in enumerate(models):
            stats = results[idx] or {}
            if stats.get("day") != today:
                await self._reset_model_stats(client, model, today)
                mapped[model] = {}
            else:
                mapped[model] = stats
        return mapped

    async def record_success(self, model: str, latency_ms: int) -> None:
        now = int(time.time())
        today = self._current_day()
        client = await self._get_redis()
        if client is None:
            async with self._lock:
                stats = self._memory.get(model, {})
                if stats.get("day") != today:
                    stats = {"day": today, **self._reset_fields()}
                success = int(stats.get("success", 0)) + 1
                fail = int(stats.get("fail", 0))
                avg_latency = float(stats.get("avg_latency_ms", 0) or 0)
                avg_latency = (avg_latency * 0.8) + (latency_ms * 0.2) if avg_latency else float(latency_ms)
                stats.update({
                    "day": today,
                    "success": success,
                    "fail": fail,
                    "avg_latency_ms": avg_latency,
                    "last_success_ts": now,
                    "fail_streak": 0,
                })
                self._memory[model] = stats
            return

        key = self._key(model)
        day = await client.hget(key, "day")
        if day != today:
            await self._reset_model_stats(client, model, today)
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
        today = self._current_day()
        client = await self._get_redis()
        if client is None:
            async with self._lock:
                stats = self._memory.get(model, {})
                if stats.get("day") != today:
                    stats = {"day": today, **self._reset_fields()}
                fail = int(stats.get("fail", 0)) + 1
                fail_streak = int(stats.get("fail_streak", 0)) + 1
                stats.update({
                    "day": today,
                    "fail": fail,
                    "last_fail_ts": now,
                    "fail_streak": fail_streak,
                    "last_fail_status": status or 0,
                })
                self._memory[model] = stats
            return

        key = self._key(model)
        day = await client.hget(key, "day")
        if day != today:
            await self._reset_model_stats(client, model, today)
        async with client.pipeline() as pipe:
            pipe.hincrby(key, "fail", 1)
            pipe.hincrby(key, "fail_streak", 1)
            pipe.hset(key, "last_fail_ts", now)
            pipe.hset(key, "last_fail_status", status or 0)
            if self._ttl:
                pipe.expire(key, self._ttl)
            await pipe.execute()
