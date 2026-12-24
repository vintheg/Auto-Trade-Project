import unittest
import numpy as np
import pandas as pd
from rl_research.core import Costs,MarketEnv,SYMBOLS
from rl_research.baselines import weights
from rl_research.evaluator import evaluate


def fixture():
    idx = pd.date_range("2024-01-03 14:30",periods=5,freq="5min",tz="UTC")
    fields = dict(open=[50,100,110,80,90],close=[99,105,108,88,91],high=[101,111,120,99,100],low=[49,98,100,70,80],volume=[10000]*5)
    return pd.DataFrame({(f,s):v for f,v in fields.items() for s in SYMBOLS}, index=idx)


class Foundation(unittest.TestCase):
    def test_independent_ledgers(self):
        bars = fixture()
        for costs in [Costs(0,0,0),Costs()]:
            actions = [1,2,2,0,0]
            env = MarketEnv(bars,bars["close"],costs)
            env.reset()
            rows = evaluate(bars,lambda i,row:weights(actions[i]),costs)
            for i,action in enumerate(actions[:-1],1):
                *_,info = env.step(action)
                self.assertAlmostEqual(rows[i]["cash"],info["cash"])
                self.assertAlmostEqual(rows[i]["equity"],info["equity"])
                self.assertEqual(rows[i]["qty"],info["qty"].tolist())
                self.assertFalse(rows[i]["errors"])
                self.assertEqual(len(rows[i]["fills"]),len(info["fills"]))
                for a,b in zip(rows[i]["fills"],info["fills"]):
                    self.assertEqual(a[:2],b[:2])
                    np.testing.assert_allclose(a[2:],b[2:])
            if costs.fee==0:
                self.assertEqual(rows[1]["equity"],10500)
                self.assertEqual(rows[-1]["cash"],9000)

    def test_future_mutation(self):
        b = fixture()
        changed = b.copy()
        changed.iloc[2:] *= 2
        def prefix(frame):
            env = MarketEnv(frame,frame["close"])
            return env.reset()[0],env.step(1)[0],env.cash
        for a,c in zip(prefix(b),prefix(changed)):
            np.testing.assert_equal(a,c)

    def test_windows_skip_missing_sessions(self):
        from rl_research.history import windows
        import exchange_calendars as xc
        days = xc.get_calendar("XNYS").sessions_in_range("2024-01-02","2024-02-20")
        idx = pd.DatetimeIndex(days).tz_localize("UTC").delete(3)
        bars = pd.DataFrame(index=idx)
        pairs = list(windows(bars,10))
        self.assertTrue(pairs)
        self.assertTrue(all(end-start==9 and start>=3 for start,end in pairs))

    def test_cached_export_and_split_boundaries(self):
        import json
        import tempfile
        from pathlib import Path
        import exchange_calendars as xc
        from rl_research.history import download,load
        cal = xc.get_calendar("XNYS")
        days = cal.sessions_in_range("2024-01-02","2024-04-02")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            idx = pd.DatetimeIndex([t for d in days for t in pd.date_range(
                cal.session_open(d),cal.session_close(d),freq="5min",inclusive="left")])
            frame = pd.MultiIndex.from_product([idx,SYMBOLS],names=["t","symbol"]).to_frame(index=False)
            frame = frame.assign(o=100,h=102,l=99,c=101,v=1000).iloc[1:]
            source = tmp/"export.csv"
            frame.to_csv(source,index=False)
            root = download(days[0],days[-1],"iex",tmp,source)
            meta = json.loads((root/"manifest.json").read_text())
            self.assertIn(str(days[0].date()),meta["gaps"])
            train,val,test = [load(root,s) for s in ["train","validation","test"]]
            self.assertLess(train.index[-1],val.index[0])
            self.assertLess(val.index[-1],test.index[0])
            self.assertEqual(meta["feed"],"iex")
