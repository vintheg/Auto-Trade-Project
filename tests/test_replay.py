import unittest
from trading.replay import replay, SOURCE


class ReplayTests(unittest.TestCase):
    def test_decision_timing_and_accounting(self):
        rows = replay(SOURCE.read_bytes())["sessions"]
        self.assertEqual([r["quantity"] for r in rows[:3]], [0, 0, 1])
        self.assertEqual(rows[2]["equity"], 998.98)
        for row in rows:
            self.assertAlmostEqual(row["equity"], row["cash"] + row["units"] * row["close"])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            replay(b"date,open,close\n2025-01-01,1,1\n2025-01-01,2,2\n")
