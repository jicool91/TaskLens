from context_store import ContextStore


class ContextService:
    def __init__(self, store: ContextStore):
        self._store = store

    async def get_history(self, chat_id: int):
        return await self._store.get_history(chat_id)

    async def append(self, chat_id: int, role: str, text: str) -> None:
        await self._store.append(chat_id, role, text)

    async def clear(self, chat_id: int) -> None:
        await self._store.clear(chat_id)
