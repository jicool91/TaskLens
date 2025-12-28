import unittest

from context_store import ContextStore


class ContextStoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_append_get_clear_in_memory(self):
        store = ContextStore(max_length=3, ttl_seconds=3600, redis_url=None)
        await store.append(1, "user", "hello")
        await store.append(1, "model", "hi")
        history = await store.get_history(1)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["role"], "user")

        await store.clear(1)
        history = await store.get_history(1)
        self.assertEqual(history, [])

    async def test_max_length_trim(self):
        store = ContextStore(max_length=2, ttl_seconds=3600, redis_url=None)
        await store.append(1, "user", "one")
        await store.append(1, "model", "two")
        await store.append(1, "user", "three")
        history = await store.get_history(1)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["parts"][0], "two")


if __name__ == "__main__":
    unittest.main()
