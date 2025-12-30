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
        from services.repository import Repository

        user_id = 123
        self.database.add_or_update_user(user_id, "user", "User")
        self.database.increment_request_count(user_id, "private")
        self.database.increment_request_count(user_id, "private")

        limits = LimitsService(free_tier_limit=2, paid_tier_limit=5, pro_tier_limit=10, group_tier_limit=20, repo=Repository())
        self.assertFalse(limits.is_allowed(user_id, "private"))

    def test_paid_user_allowed(self):
        from services.limits import LimitsService
        from services.repository import Repository

        user_id = 456
        self.database.add_or_update_user(user_id, "paid_user", "Paid")
        self.database.update_user_subscription(user_id, "paid", 30)

        limits = LimitsService(free_tier_limit=1, paid_tier_limit=2, pro_tier_limit=4, group_tier_limit=8, repo=Repository())
        self.assertTrue(limits.is_allowed(user_id, "private"))

        self.database.increment_request_count(user_id, "private")
        self.database.increment_request_count(user_id, "private")
        self.assertFalse(limits.is_allowed(user_id, "private"))


if __name__ == "__main__":
    unittest.main()
