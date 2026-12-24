import unittest
from trading.paper import trade_ledger, expectancy


class AccountingTests(unittest.TestCase):
    def test_round_trips_and_mark(self):
        rows = [dict(date=str(i), open=p, close=p+1, quantity=q, cost=0.02)
                for i, (p, q) in enumerate([(10, 1), (13, -1), (14, 1), (12, -1), (9, 1)])]
        trades = trade_ledger(rows)
        self.assertEqual([t["Net P&L"] for t in trades], [2.96, -2.04, 0.98])
        self.assertAlmostEqual(float(expectancy(trades)["mean"]), 0.46)
        self.assertEqual(float(expectancy(trades, 1)["mean"]), -2.04)
        self.assertIsNone(expectancy(trades[-1:])["mean"])
