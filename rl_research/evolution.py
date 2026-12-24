"""Three prespecified, validation-ranked generations. Only the final round may test."""
import argparse
import importlib
import json
from dataclasses import asdict
from pathlib import Path
import traceback

import gymnasium as gym
import numpy as np
import pandas as pd
import torch
from stable_baselines3 import DQN
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor

from .core import Costs
from .experiment import SEEDS, assess, digest, dump, freeze_selection, record
from .history import load, windows
from .short_study import DecisionEnv, signals as original_signals

ROUNDS = [
    "calendar dispersion gaps entropy underwater semibeta range_nesting participation".split(),
    "leadlag runs liquidity_drought breadth_thrust tail_balance phase_shift impact fiscal_clock".split(),
    "upside_convexity amihud time_reversal changepoint acceleration concentration streak_hazard session_skew".split()
]
STEPS = 6000
POINTS = 100.0


def signals(bot,bars):
    if bot in ("overnight_gate","auction_pressure"):
        return original_signals(bot,bars)
    module = f"rl_research.{bot}_v1"
    if importlib.util.find_spec(module) is None:
        module = f"rl_research.archived_proposals.{bot}_v1"
    return importlib.import_module(module).signals(bars)


class EpisodeDecisionEnv(gym.Env):
    """Build signals from exactly the observations available in evaluator windows."""

    def __init__(self, bars, bot, costs, starts, ends):
        self.bars = bars
        self.bot = bot
        self.costs = costs
        self.intervals = list(zip(starts, ends, strict=True))
        self.episode = self._episode(0)
        self.action_space = self.episode.action_space
        self.observation_space = self.episode.observation_space

    def _episode(self, index):
        start, end = self.intervals[index]
        block = self.bars.iloc[start:end+1]
        return DecisionEnv(block, signals(self.bot, block), self.costs, [0], [len(block)-1])

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.episode = self._episode(self.np_random.integers(len(self.intervals)))
        return self.episode.reset(seed=seed, options=options)

    def step(self, action):
        return self.episode.step(action)


def ranking(frame):
    grouped = frame[frame.seed!=0].groupby(["bot","factor","window"]).net.median()
    scores = grouped.groupby(["bot","factor"]).median().unstack()
    scores.columns = ["standard","stress"]
    scores["worst"] = grouped.xs(1,level="factor").groupby("bot").min()
    return scores.reset_index().sort_values(["standard","stress","worst","bot"],ascending=[False,False,False,True])


def finalize_active(base):
    """Retain final-round seed replicas and remove superseded tournament weights."""
    final = base/"round-3"
    keep = json.loads((final/"survivors.json").read_text())["active"]
    validation = pd.read_csv(final/"validation.csv")
    models = {}
    retired = []
    for round_number in (1,2,3):
        root = base/f"round-{round_number}"
        config = json.loads((root/"config.json").read_text())
        for bot in config["bots"]:
            for seed in config["seeds"]:
                folder = root/f"{bot}-{seed}"
                path = folder/"policy.zip"
                sha = json.loads((folder/"complete.json").read_text())["sha256"]
                live = round_number==3 and bot in keep
                if path.exists() and digest(path)!=sha:
                    raise ValueError("Unexpected checkpoint content: "+str(path))
                if live:
                    if not path.is_file():
                        raise ValueError("Missing active checkpoint: "+str(path))
                    models.setdefault(bot,{})[str(seed)] = dict(path=str(path.relative_to(base)),sha256=sha)
                else:
                    retired.append(path)
    for bot in keep:
        medians = validation[(validation.bot==bot)&(validation.factor==1)].groupby("seed").net.median()
        models[bot]["representative_seed"] = int(medians.sort_values(kind="stable").index[len(medians)//2])
    dump(base/"active.json",dict(round=3,strategies=keep,models=models))
    for path in retired:
        path.unlink(missing_ok=True)


def run(base,history,round_number):
    root=base/f"round-{round_number}"
    previous=base.parent/"short-study" if round_number==1 else base/f"round-{round_number-1}"
    survivors=ranking(pd.read_csv(previous/"validation.csv")).bot.iloc[:2].tolist()
    bots=survivors+ROUNDS[round_number-1]
    costs=Costs()
    cfg=dict(history=str(history.resolve()),manifest=digest(history/"manifest.json"),steps=STEPS,
             bots=bots,seeds=SEEDS,decision_minutes=65,gamma=1.,reward_points_per_log_return=POINTS,
             costs=asdict(costs),parents=survivors,round=round_number)
    cfg["feature_history"] = "episode-local-v1"
    root.mkdir(parents=True,exist_ok=True)
    if (root/"survivors.json").exists():
        raise ValueError("Round already finalized")
    if (root/"config.json").exists():
        saved = json.loads((root/"config.json").read_text())
        if "feature_history" not in saved:
            del cfg["feature_history"]  # Resume pre-review runs with their original feature history.
        if saved != cfg:
            raise ValueError("Run configuration changed")
    dump(root/"config.json",cfg)
    torch.set_num_threads(1)
    try:
        bars=load(history,"train")
        starts,ends=zip(*windows(bars,1))
        entries=[]
        expected_mask=((bars.index.tz_convert("America/New_York").hour*60+
                        bars.index.tz_convert("America/New_York").minute-570)//5)%13==0
        for bot in bots:
            inputs=signals(bot,bars)
            x,target,mask=inputs
            if (len(x)!=len(bars) or x.ndim!=2 or not np.isfinite(x).all() or
                not np.isin(target,np.arange(6)).all() or not np.array_equal(mask,expected_mask)):
                raise ValueError(f"Invalid signals from {bot}")
            for a,b in zip(inputs,signals(bot,bars.iloc[:173])):
                np.testing.assert_allclose(a[:173],b,err_msg=f"Noncausal inputs from {bot}")
            for seed in SEEDS:
                folder=root/f"{bot}-{seed}"
                entries.append((bot,seed))
                if (folder/"complete.json").exists():
                    if digest(folder/"policy.zip")!=json.loads((folder/"complete.json").read_text())["sha256"]:
                        raise ValueError("Checkpoint changed")
                    continue
                folder.mkdir(exist_ok=True)
                record(root,phase="train",bot=bot,seed=seed,status="started")
                if cfg.get("feature_history") == "episode-local-v1":
                    env=EpisodeDecisionEnv(bars,bot,costs,starts,ends)
                else:
                    env=DecisionEnv(bars,inputs,costs,starts,ends)
                env=Monitor(gym.wrappers.TransformReward(env,lambda r:float(r*POINTS)),str(folder/"episodes"))
                model=DQN("MlpPolicy",env,seed=seed,device="cpu",gamma=1.0,buffer_size=8192,
                          learning_starts=256,batch_size=64,train_freq=4,gradient_steps=1,
                          policy_kwargs=dict(net_arch=[32,32]))
                model.set_logger(configure(str(folder),["csv"]))
                model.learn(STEPS,log_interval=1)
                model.save(folder/"policy")
                env.close()
                dump(folder/"complete.json",dict(sha256=digest(folder/"policy.zip")))
                record(root,phase="train",bot=bot,seed=seed,status="completed")
        df=assess(root,history,"validation",entries,costs,signals)
        ranked=ranking(df)
        ranked.to_csv(root/"ranking.csv",index=False)
        keep=ranked.bot.iloc[:5 if round_number==3 else 2].tolist()
        if round_number==3:
            freeze_selection(root,df)
            finalists=json.loads((root/"selection.json").read_text())["finalists"]
            if finalists:
                with (history/"test-consumed.lock").open("x") as f:
                    f.write(str(root.resolve()))
                assess(root,history,"test",[(r["bot"],r["seed"]) for r in finalists],costs,signals)
            else:
                record(root,phase="test",status="no finalists")
        else:
            dump(root/"selection.json",dict(finalists=[],intermediate=True))
        dump(root/"survivors.json",dict(active=keep,retired=[b for b in bots if b not in keep]))
        if round_number==3:
            finalize_active(base)
        else:
            dump(base/"active.json",dict(round=round_number,strategies=keep))
    except Exception:
        record(root,status="failed",error=traceback.format_exc())
        raise


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("round",choices=[1,2,3],type=int)
    p.add_argument("--base",type=Path,default=Path("artifacts/evolution"))
    p.add_argument("--history",type=Path,default=Path("artifacts/history/2022-01-03_2025-12-31_iex"))
    args=p.parse_args()
    run(args.base,args.history,args.round)
