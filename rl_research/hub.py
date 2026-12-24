"""Serialized, offline studies with immutable contender lineage. No broker client."""
import argparse
from dataclasses import asdict, dataclass
import fcntl
import json
from pathlib import Path
import shutil
import uuid

import gymnasium as gym
import numpy as np
import torch
from stable_baselines3 import DQN
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor

from .core import Costs, SYMBOLS
from .evolution import EpisodeDecisionEnv, ranking, signals
from .experiment import SEEDS, assess, digest, record
from .history import load, windows
from .short_study import DecisionEnv

ROOT=Path(__file__).resolve().parents[1]
STORE=ROOT/"artifacts/hub"
HISTORY=ROOT/"artifacts/history/2022-01-03_2025-12-31_iex"
BOTS=("overnight_gate","auction_pressure","concentration","time_reversal","changepoint")


@dataclass(frozen=True)
class Settings:
    strategies: tuple = ("overnight_gate","auction_pressure")
    steps: int = 2000
    learning_rate: float = .0001
    gamma: float = 1.
    range_limit_bps: float = 100.
    spread_bps: float = 2.
    slippage_bps: float = 1.
    fee_bps: float = 1.

    def __post_init__(self):
        if not self.strategies or not set(self.strategies)<=set(BOTS) or len(set(self.strategies))!=len(self.strategies):
            raise ValueError("Select distinct supported rules")
        if type(self.steps)!=int or not 256<=self.steps<=100000:
            raise ValueError("Decision budget must be between 256 and 100000")
        if not 0<self.learning_rate<=.1 or not 0<=self.gamma<=1 or not 0<self.range_limit_bps<=10000:
            raise ValueError("Invalid learning or range parameters")
        Costs(self.spread_bps,self.slippage_bps,self.fee_bps)


def save(path,value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,indent=2,allow_nan=False))
    temp.replace(path)


def rule(bot,block,limit):
    x,targets,clock=signals(bot,block)
    targets=np.asarray(targets).copy()
    if limit is not None:
        ranges=((block["high"]-block["low"])/block["close"]*10000).loc[:,SYMBOLS].to_numpy()
        selected=ranges[np.arange(len(block)),np.maximum(targets-1,0)]
        targets[selected>limit]=0
    return x,targets,clock


class RuleEnv(EpisodeDecisionEnv):
    def __init__(self,bars,bot,costs,starts,ends,limit):
        self.limit=limit
        super().__init__(bars,bot,costs,starts,ends)

    def _episode(self,index):
        start,end=self.intervals[index]
        block=self.bars.iloc[start:end+1]
        return DecisionEnv(block,rule(self.bot,block,self.limit),self.costs,[0],[len(block)-1])


def previous():
    latest=STORE/"latest.json"
    if latest.exists():
        parent=STORE/json.loads(latest.read_text())["id"]
        return parent,json.loads((parent/"contender.json").read_text())
    base=ROOT/"artifacts/evolution"
    active=json.loads((base/"active.json").read_text())
    bot=active["strategies"][0]
    return base,dict(id="round-3",strategy=bot,limit=None,
                     seeds={str(s):active["models"][bot][str(s)] for s in SEEDS})


def run(settings):
    STORE.mkdir(parents=True,exist_ok=True)
    with (STORE/"worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("A study is already running") from None
        root=STORE/uuid.uuid4().hex
        root.mkdir()
        save(root/"status.json",{"state":"running"})
        try:
            parent,prior=previous()
            execute(root,settings,parent,prior)
            save(root/"status.json",{"state":"complete"})
            save(STORE/"latest.json",{"id":root.name})
        except Exception as exc:
            save(root/"status.json",{"state":"failed","error":str(exc)})
            raise
        return root


def execute(root,settings,parent,prior):
    costs=Costs(settings.spread_bps,settings.slippage_bps,settings.fee_bps)
    candidates=list(dict.fromkeys([prior["strategy"],*settings.strategies]))
    save(root/"config.json",dict(parameters=asdict(settings),parent=prior["id"],candidates=candidates,
         manifest=digest(HISTORY/"manifest.json"),seeds=SEEDS,parent_models=prior["seeds"],
         code_sha256={name:digest(Path(__file__).with_name(name)) for name in
                      ["hub.py","evolution.py","short_study.py","core.py","experiment.py","evaluator.py","concentration_v1.py","time_reversal_v1.py","changepoint_v1.py"]}))
    bars=load(HISTORY,"train")
    starts,ends=zip(*windows(bars,1))
    entries=[]
    torch.set_num_threads(1)
    for seed in SEEDS:
        stored=prior["seeds"][str(seed)]
        source=parent/stored["path"]
        if digest(source)!=stored["sha256"]:
            raise ValueError("Parent policy checksum failed")
        folder=root/f"incumbent-{seed}"
        folder.mkdir()
        shutil.copyfile(source,folder/"policy.zip")
        entries.append(("incumbent",seed))
    for bot in candidates:
        sample=bars.iloc[:200]
        for full,prefix in zip(rule(bot,sample,settings.range_limit_bps),rule(bot,sample.iloc[:121],settings.range_limit_bps)):
            np.testing.assert_allclose(full[:121],prefix,err_msg=f"Causal prefix check failed for {bot}")
        for seed in SEEDS:
            record(root,phase="train",bot=bot,seed=seed,status="started")
            folder=root/f"{bot}-{seed}"
            folder.mkdir()
            env=RuleEnv(bars,bot,costs,starts,ends,settings.range_limit_bps)
            env=Monitor(gym.wrappers.TransformReward(env,lambda r:100*r),str(folder/"episodes"))
            model=DQN("MlpPolicy",env,seed=seed,device="cpu",gamma=settings.gamma,
                      learning_rate=settings.learning_rate,learning_starts=128,buffer_size=8192,
                      policy_kwargs=dict(net_arch=[32,32]))
            if bot==prior["strategy"]:
                frozen=DQN.load(root/f"incumbent-{seed}"/"policy.zip",device="cpu")
                model.policy.load_state_dict(frozen.policy.state_dict())
            model.set_logger(configure(str(folder),["csv"]))
            model.learn(settings.steps,log_interval=1)
            model.save(folder/"policy")
            env.close()
            entries.append((bot,seed))
            record(root,phase="train",bot=bot,seed=seed,status="complete")

    def inputs(key,block):
        if key=="incumbent":
            return rule(prior["strategy"],block,prior["limit"])
        return rule(key,block,settings.range_limit_bps)

    scores=assess(root,HISTORY,"validation",entries,costs,inputs)
    ranks=ranking(scores)
    # Preserve the frozen model on a numerical tie.
    ranks["incumbent"]=ranks.bot.eq("incumbent")
    ranks=ranks.sort_values(["standard","stress","worst","incumbent","bot"],ascending=[False,False,False,False,True])
    ranks.to_csv(root/"ranking.csv",index=False)
    winner=ranks.bot.iloc[0]
    paths={str(s):dict(path=f"{winner}-{s}/policy.zip",sha256=digest(root/f"{winner}-{s}/policy.zip")) for s in SEEDS}
    save(root/"contender.json",dict(id=root.name,parent=prior["id"],strategy=prior["strategy"] if winner=="incumbent" else winner,
         limit=prior["limit"] if winner=="incumbent" else settings.range_limit_bps,entry=winner,seeds=paths))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path)
    args=p.parse_args()
    print(run(Settings(**json.loads(args.config.read_text())) if args.config else Settings()))
