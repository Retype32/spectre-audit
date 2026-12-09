"""
tests/test_verdicts.py — Unit tests for duplicate verdict persistence.
"""
import os
import tempfile
import unittest

from verdicts import load_verdicts, save_verdict, verdict_key


class TestVerdicts(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._db = os.path.join(self._tmp.name, "duplicate_verdicts.csv")

    def tearDown(self):
        self._tmp.cleanup()

    def test_verdict_key_normalises_amount(self):
        k1 = verdict_key("01.02.2026", "10001", "SLIP-1", 100.0)
        k2 = verdict_key("01.02.2026", "10001", "SLIP-1", "100.000")
        self.assertEqual(k1, k2)
        self.assertEqual(k1, "01.02.2026|10001|SLIP-1|100.0")

    def test_missing_db_returns_empty(self):
        self.assertEqual(load_verdicts(self._db), {})

    def test_save_and_upsert_verdict(self):
        key = verdict_key("01.02.2026", "10001", "SLIP-1", 250.5)
        save_verdict(key, "Cashier1", "confirmed", db_path=self._db)
        self.assertEqual(load_verdicts(self._db), {key: "confirmed"})

        # Upsert same key to cleared
        save_verdict(key, "Cashier1", "cleared", db_path=self._db)
        self.assertEqual(load_verdicts(self._db), {key: "cleared"})


if __name__ == "__main__":
    unittest.main()
