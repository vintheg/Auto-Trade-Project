import unittest

import numpy as np
import pandas as pd
from rl_research.core import Costs, MarketEnv, SYMBOLS
from rl_research.short_study import DecisionEnv, STRATEGIES, signals


class Decisions(unittest.TestCase):
    def test_causal_inputs_and_block_accounting(self):
        days = [("2024-11-27",78),("2024-11-29",42),("2024-12-02",78)]
        index = pd.DatetimeIndex([t for d,n in days for t in pd.date_range(
            d+" 09:30",periods=n,freq="5min",tz="America/New_York")]).tz_convert("UTC")
        close = pd.DataFrame(np.arange(len(index)*5).reshape(-1,5)/100+100,index=index,columns=SYMBOLS)
        bars = pd.concat(dict(open=close,close=close+.1,high=close+.2,low=close-.2,volume=close*100),axis=1)
        for strategy in STRATEGIES:
            inputs = signals(strategy,bars)
            for full,partial in zip(inputs,signals(strategy,bars.iloc[:99])):
                np.testing.assert_allclose(full[:99],partial)
            macro = DecisionEnv(bars,inputs,Costs(),[0],[len(bars)-1])
            micro = MarketEnv(bars,inputs[0])
            macro.reset(); micro.reset()
            rng = np.random.default_rng(12)
            while macro.i<macro.end:
                action=int(rng.integers(2))
                target=action*inputs[1][macro.i]
                _,reward,_,_,result=macro.step(action)
                rewards=[]
                while micro.i<macro.i:
                    _,r,_,_,expected=micro.step(int(target))
                    rewards.append(r)
                self.assertAlmostEqual(sum(rewards),reward)
                self.assertAlmostEqual(expected["equity"],result["equity"])
                self.assertAlmostEqual(expected["cash"],result["cash"])
