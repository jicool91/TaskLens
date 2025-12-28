import importlib
import os
import tempfile
import unittest


class PaymentsDbTests(unittest.TestCase):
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

    def test_payment_idempotency(self):
        provider = "stars"
        payment_id = "abc123"
        self.assertFalse(self.database.is_payment_processed(provider, payment_id))
        self.database.mark_payment_processed(provider, payment_id)
        self.assertTrue(self.database.is_payment_processed(provider, payment_id))


if __name__ == "__main__":
    unittest.main()
