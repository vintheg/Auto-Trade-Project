import unittest

import numpy as np
import pandas as pd

from rl_research.core import Costs, SYMBOLS
from rl_research.evolution import EpisodeDecisionEnv, signals
from rl_research.strategy_review import rule_policy


class Attribution(unittest.TestCase):
    def test_rule_obeys_clock_and_cash(self):
        choose = rule_policy([3,0,0],[True,False,True])
        self.assertEqual(choose(0,{}),[0,0,1,0,0])
        self.assertIsNone(choose(1,{}))
        self.assertEqual(choose(2,{}),[0]*5)

    def test_training_starts_with_evaluation_features(self):
        idx = pd.date_range("2024-06-03 09:30",periods=78,freq="5min",tz="America/New_York")
        prices = pd.DataFrame(100+np.arange(390).reshape(78,5)/100,index=idx,columns=SYMBOLS)
        bars = pd.concat(dict(open=prices,close=prices,high=prices+1,low=prices-1,volume=prices*100),axis=1)
        env = EpisodeDecisionEnv(bars,"concentration",Costs(),[26],[77])
        obs,_ = env.reset(seed=11)
        expected,_,_ = signals("concentration",bars.iloc[26:])
        np.testing.assert_array_equal(obs[:-6],expected[0])
        self.assertFalse(np.array_equal(obs[:-6],signals("concentration",bars)[0][26]))
        self.assertTrue(np.isfinite(env.step(1)[1]))
