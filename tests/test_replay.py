import unittest
from decimal import Decimal
from research.registry import REGISTRY, DEFAULT_MODEL
from trading.replay import replay, SOURCE


class ReplayTests(unittest.TestCase):
    def test_decision_timing_and_accounting(self):
        rows = replay(SOURCE.read_bytes())["sessions"]
        self.assertEqual([r["forecast_ready"] for r in rows[:3]], [False, False, True])
        self.assertEqual([r["quantity"] for r in rows[:6]], [0, 0, 0, 0, 0, 1])
        self.assertEqual(rows[5]["equity"], 1002.98)
        for row in rows:
            self.assertAlmostEqual(row["equity"], row["cash"] + row["units"] * row["close"])

    def test_registered_linear_forecast(self):
        pair = REGISTRY[DEFAULT_MODEL]
        for moves, expected in [([1, 3, 5], 7), ([3, 2, 1], 0), ([0, -1, -2], -3)]:
            score = pair.predict(list(map(Decimal, moves)))
            self.assertEqual(score, expected)
            self.assertEqual(pair.decide(score), int(expected > 0))

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            replay(b"date,open,close\n2025-01-01,1,1\n2025-01-01,2,2\n")
