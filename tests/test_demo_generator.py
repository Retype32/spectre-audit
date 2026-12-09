"""
tests/test_demo_generator.py — End-to-end tests for demo data generation and report ingestion.
"""
import tempfile
import unittest

from scripts.generate_demo_data import generate_demo_dataset
from utils_core import analyze_integrity, load_db_map, load_transaction_report, parse_denoms


class TestDemoGeneratorAndIngestion(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._files = generate_demo_dataset(self._tmp.name, seed=123)

    def tearDown(self):
        self._tmp.cleanup()

    def test_cash_processing_report_integrity_detection(self):
        cmap = load_db_map(str(self._files["cashier_db"]))
        self.assertEqual(len(cmap), 8)
        self.assertEqual(cmap["10001"], "Cashier1")

        raw_df, kind = load_transaction_report(str(self._files["cash_processing_report"]))
        self.assertEqual(kind, "Cash Processing")

        res = analyze_integrity(raw_df, cmap=cmap)
        self.assertGreaterEqual(res["dup_pairs"], 1)
        self.assertGreaterEqual(res["sus_pairs"], 1)
        self.assertGreaterEqual(res["shared_count"], 1)
        self.assertIn("Cashier Name", res["df"].columns)

    def test_type2_processing_report_detection(self):
        raw_df, kind = load_transaction_report(str(self._files["type2_report"]))
        self.assertEqual(kind, "Type 2 Processing System")
        self.assertIn("Operator Id", raw_df.columns)
        self.assertIn("Total Processed", raw_df.columns)
        self.assertEqual(len(raw_df), 15)

    def test_parse_denoms_matches_auto2_demo_entries(self):
        parsed = parse_denoms("€100 in 50s, €50 in 10s, €10.50 in coins")
        self.assertEqual(parsed["50"], 100.0)
        self.assertEqual(parsed["10"], 50.0)
        self.assertEqual(parsed["coins"], 10.5)
        self.assertEqual(round(sum(parsed.values()), 2), 160.5)


if __name__ == "__main__":
    unittest.main()
