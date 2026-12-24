import unittest
import numpy as np

from rl_research.matched import schedules
from rl_research.hub import Settings


class TrainingHub(unittest.TestCase):
    def test_exact_matching(self):
        options=list(schedules(["short","short","weekend","weekend","terminal"],[1,2,4]))
        self.assertEqual(len(options),4)
        self.assertEqual(len(set(map(tuple,options))),4)
        for ids in options:
            self.assertEqual(len(set(ids)&{0,1}),1)
            self.assertEqual(len(set(ids)&{2,3}),1)
            self.assertIn(4,ids)
        self.assertEqual(list(schedules(["a","b"],[])),[[]])

    def test_settings(self):
        for values in [dict(steps=-1),dict(strategies=["unknown"]),dict(gamma=np.nan),
                       dict(range_limit_bps=np.nan),dict(slippage_bps=-1)]:
            with self.assertRaises(ValueError):
                Settings(**values)

    def test_matched_cashflows_reconcile_with_broker(self):
        import pandas as pd
        from rl_research.baselines import weights
        from rl_research.core import Costs, SYMBOLS
        from rl_research.evaluator import evaluate
        from rl_research.matched import comparison
        from rl_research.short_study import signals
        dates=pd.bdate_range("2024-03-04",periods=4)
        times=pd.DatetimeIndex([t for d in dates for t in pd.date_range(
            str(d.date())+" 09:30",periods=78,freq="5min",tz="America/New_York")])
        p=pd.DataFrame(100+np.arange(len(times)*5).reshape(-1,5)/100,index=times,columns=SYMBOLS)
        bars=pd.concat(dict(open=p,close=p+.1,high=p+.2,low=p-.2,volume=p*100),axis=1)
        _,targets,clock=signals("overnight_gate",bars)
        chosen={0,3}
        def decide(i,row):
            return weights(int(targets[i] and i//78 in chosen)) if clock[i] else None
        result=comparison(bars,evaluate(bars,decide,Costs()),Costs())
        self.assertEqual(result["accepted"],2)
        self.assertEqual(result["schedules"],3)

    def test_preview_rejects_incomplete_and_missing_bars(self):
        import pandas as pd
        from rl_research.preview import inspect_decision
        start=pd.Timestamp("2024-03-04 09:30",tz="America/New_York")
        bars=pd.DataFrame(index=[start,start+pd.Timedelta(minutes=10)])
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            inspect_decision(bars,10000,[0]*5,bars.index[-1],11,"a"*32)
        with self.assertRaisesRegex(ValueError,"Missing"):
            inspect_decision(bars,10000,[0]*5,bars.index[-1]+pd.Timedelta(minutes=5),11,"a"*32)
