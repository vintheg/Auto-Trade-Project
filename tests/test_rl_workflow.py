import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from stable_baselines3 import DQN

from rl_research.core import Costs, MarketEnv, SYMBOLS
from rl_research.experiment import BOTS, assess, digest, features


class Workflow(unittest.TestCase):
    def test_all_features_and_replay(self):
        days = pd.bdate_range("2024-03-04",periods=10,tz="UTC")
        index = pd.DatetimeIndex([t for d in days for t in pd.date_range(d+pd.Timedelta(hours=15),periods=78,freq="5min")])
        rng = np.random.default_rng(11)
        price = 100*np.exp(rng.normal(0,.001,(len(index),5)).cumsum(axis=0))
        bars = pd.concat({k:pd.DataFrame(a,index=index,columns=SYMBOLS) for k,a in
                          dict(open=price,high=price*1.003,low=price*.997,close=price,volume=price*100).items()},axis=1)
        for b in BOTS:
            x = features(b,bars)
            np.testing.assert_allclose(x[:185],features(b,bars.iloc[:185]),err_msg=b)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/"validation.csv"
            bars.to_csv(path)
            (root/"manifest.json").write_text(json.dumps({"splits":{"validation":{"sha256":digest(path)}}}))
            bot = BOTS[0]
            folder = root/f"{bot}-11"
            folder.mkdir()
            env = MarketEnv(bars,features(bot,bars))
            model = DQN("MlpPolicy",env,learning_starts=5,batch_size=4,buffer_size=16,seed=11,device="cpu")
            model.learn(12)
            model.save(folder/"policy")
            report = assess(root,root,"validation",[(bot,11)],Costs())
            self.assertEqual(len(report),10)
            self.assertTrue((report[report.bot=="cash"].net==0).all())
