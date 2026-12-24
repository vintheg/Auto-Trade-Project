import unittest
import pandas as pd
from rl_research.evolution import ranking, ROUNDS


class Selection(unittest.TestCase):
    def test_ties_use_stress_then_worst_then_name(self):
        rows=[]
        for bot,standard,stress in [
            ("cash",[0,0],[0,0]),("a",[.01,.03],[0,.02]),
            ("b",[.02,.02],[0,.02]),("c",[.02,.02],[.02,.02])]:
            for factor,scores in [(1,standard),(2,stress)]:
                for w,score in enumerate(scores):
                    for seed in ([0] if bot=="cash" else [11,29,47]):
                        rows.append(dict(bot=bot,seed=seed,factor=factor,window=w,net=score))
        self.assertEqual(ranking(pd.DataFrame(rows)).bot.tolist(),["c","b","a"])

    def test_three_distinct_proposal_batches(self):
        self.assertEqual([len(r) for r in ROUNDS],[8,8,8])
        self.assertEqual(len(set(sum(ROUNDS,[]))),24)
