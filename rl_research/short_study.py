"""Lower-frequency binary exposure policies with shared next-open accounting."""
import argparse
from dataclasses import asdict
from pathlib import Path
import json
import traceback

import exchange_calendars as xc
import gymnasium as gym
import numpy as np
import pandas as pd
import torch
from stable_baselines3 import DQN
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor

from .core import Costs, MarketEnv, SYMBOLS
from .experiment import SEEDS, assess, digest, dump, freeze_selection, record
from .history import load, windows

STRATEGIES = ("overnight_gate", "liquidity_migration", "auction_pressure")
STEPS = 6000


def signals(strategy, bars):
    close = bars["close"].loc[:, SYMBOLS]
    high, low, volume = [bars[k].loc[:, SYMBOLS] for k in ("high","low","volume")]
    local = bars.index.tz_convert("America/New_York")
    slot = np.asarray((local.hour*60+local.minute-570)//5)
    day = pd.Index(local.date)
    boundaries = slot % 13 == 0
    clock = np.column_stack((np.sin(slot*2*np.pi/78),np.cos(slot*2*np.pi/78)))
    if strategy == "overnight_gate":
        cal = xc.get_calendar("XNYS")
        count = {d:int((cal.session_close(d)-cal.session_open(d)).total_seconds()/300) for d in day.unique()}
        eligible = slot + 13 >= np.array([count[d] for d in day])
        target = eligible.astype(int)  # SPY for the last decision block, else cash
        opening = bars["open","SPY"].groupby(day).transform("first")
        x = np.column_stack((eligible,100*(close["SPY"]/opening-1),100*(high["SPY"]-low["SPY"])/close["SPY"]))
    elif strategy == "liquidity_migration":
        dollars = volume*close
        share = dollars.div(dollars.sum(axis=1).replace(0,np.nan),axis=0)
        typical = share.groupby(day).transform(lambda a:a.shift().expanding().mean())
        score = (share-typical).fillna(0)
        target = 1+score.to_numpy().argmax(axis=1)
        x = np.column_stack((share,score))
    elif strategy == "auction_pressure":
        location = ((2*close-high-low)/(high-low).replace(0,np.nan)).fillna(0)
        signed = (location*volume).groupby(day).cumsum()
        pressure = (signed/volume.groupby(day).cumsum().replace(0,np.nan)).fillna(0)
        target = 1+pressure.to_numpy().argmax(axis=1)
        x = np.column_stack((location,pressure))
    else:
        raise ValueError(strategy)
    return np.nan_to_num(np.column_stack((clock,x))).astype(np.float32),target,boundaries


class DecisionEnv(MarketEnv):
    def __init__(self,bars,inputs,costs,starts,ends):
        x,self.targets,boundaries = inputs
        super().__init__(bars,x,costs,starts,ends)
        self.action_space = gym.spaces.Discrete(2)
        self.boundaries = np.flatnonzero(boundaries)

    def step(self,action):
        if self.i >= self.end:
            raise ValueError("Episode has ended")
        if not self.action_space.contains(action):
            raise ValueError("Expected a binary exposure decision")
        # Execute exactly once at the next open, then mark the unchanged holdings
        # at the next decision close. There are no intermediate executions.
        previous = self.cash + self.qty @ self.closes[self.i]
        target = int(action)*int(self.targets[self.i])
        idx = self.boundaries.searchsorted(self.i,side="right")
        end = min(self.end,self.boundaries[idx]) if idx<len(self.boundaries) else self.end
        _,_,_,_,info = self._execute_target(target)
        self.i = end
        equity = self.cash+self.qty@self.closes[self.i]
        info["equity"] = equity
        return self.observation(),float(np.log(equity/previous)),self.i==self.end,False,info


def run(root,history):
    root.mkdir(parents=True,exist_ok=False)
    costs = Costs()
    dump(root/"config.json",dict(history=str(history.resolve()),manifest=digest(history/"manifest.json"),
         steps=STEPS,seeds=SEEDS,bots=STRATEGIES,costs=asdict(costs),decision_minutes=65))
    torch.set_num_threads(1)
    try:
        bars = load(history,"train")
        starts,ends = zip(*windows(bars,1))
        entries = []
        for bot in STRATEGIES:
            inputs = signals(bot,bars)
            for seed in SEEDS:
                record(root,phase="train",bot=bot,seed=seed,status="started")
                folder = root/f"{bot}-{seed}"
                folder.mkdir()
                env = Monitor(DecisionEnv(bars,inputs,costs,starts,ends),str(folder/"episodes"))
                model = DQN("MlpPolicy",env,seed=seed,device="cpu",buffer_size=8192,learning_starts=256,
                            batch_size=64,train_freq=4,gradient_steps=1,policy_kwargs=dict(net_arch=[32,32]))
                model.set_logger(configure(str(folder),["csv"]))
                model.learn(STEPS,log_interval=1)
                model.save(folder/"policy")
                env.close()
                entries.append((bot,seed))
                record(root,phase="train",bot=bot,seed=seed,status="completed")
        validation = assess(root,history,"validation",entries,costs,signals)
        freeze_selection(root,validation)
        finalists = json.loads((root/"selection.json").read_text())["finalists"]
        if finalists:
            with (history/"test-consumed.lock").open("x") as f:
                f.write(str(root.resolve()))
            assess(root,history,"test",[(r["bot"],r["seed"]) for r in finalists],costs,signals)
        else:
            record(root,phase="test",status="no finalists")
    except Exception:
        record(root,status="failed",error=traceback.format_exc())
        raise


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("history",type=Path)
    args = parser.parse_args()
    run(args.run,args.history)
