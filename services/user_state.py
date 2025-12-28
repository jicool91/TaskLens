import time


class UserStateService:
    def __init__(self, ttl_seconds: int):
        self._ttl = max(1, int(ttl_seconds))

    async def touch(self, state) -> None:
        await state.update_data(_state_ts=int(time.time()))

    async def is_expired(self, state) -> bool:
        data = await state.get_data()
        ts = data.get("_state_ts")
        if not ts:
            return False
        return (time.time() - float(ts)) > self._ttl

    async def clear_if_expired(self, state) -> bool:
        if await self.is_expired(state):
            await state.clear()
            return True
        return False
