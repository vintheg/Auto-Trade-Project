import unittest
import pandas as pd
from dashboard.views import daily_profit


class DailyProfit(unittest.TestCase):
    def test_overnight_and_unrealized_pnl_reconcile(self):
        stamps = ["2024-03-01 15:00","2024-03-01 15:55","2024-03-04 09:30","2024-03-04 15:55"]
        frame = pd.DataFrame(dict(time=pd.to_datetime(stamps).tz_localize("America/New_York"),
                                  equity=[9900,10100,10050,10040]))
        self.assertEqual(daily_profit(frame).tolist(),[100,-60])
        self.assertEqual(daily_profit(frame).sum(),frame.equity.iloc[-1]-10000)
