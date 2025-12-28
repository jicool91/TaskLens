import importlib
import os
import tempfile
import unittest


class LimitsServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp_db = tempfile.NamedTemporaryFile(delete=False)
        os.environ["DB_PATH"] = self.tmp_db.name
        import database  # noqa: F401
        importlib.reload(database)
        self.database = database
        self.database.setup_database()

    def tearDown(self):
        try:
            os.unlink(self.tmp_db.name)
        except FileNotFoundError:
            pass

    def test_free_tier_limit_blocks(self):
        from services.limits import LimitsService

        user_id = 123
        self.database.add_or_update_user(user_id, "user", "User")
        self.database.increment_request_count(user_id)
        self.database.increment_request_count(user_id)

        limits = LimitsService(free_tier_limit=2, paid_tier_limit=5)
        self.assertFalse(limits.is_allowed(user_id))

    def test_paid_user_allowed(self):
        from services.limits import LimitsService

        user_id = 456
        self.database.add_or_update_user(user_id, "paid_user", "Paid")
        self.database.update_user_subscription(user_id, "paid", 30)

        limits = LimitsService(free_tier_limit=1, paid_tier_limit=2)
        self.assertTrue(limits.is_allowed(user_id))

        self.database.increment_request_count(user_id)
        self.database.increment_request_count(user_id)
        self.assertFalse(limits.is_allowed(user_id))


if __name__ == "__main__":
    unittest.main()
