"""Train on randomly sampled sessions, evaluate through the independent broker."""
import argparse
from dataclasses import asdict, replace
import hashlib
import importlib
import json
from pathlib import Path
import traceback

import numpy as np
import pandas as pd
from stable_baselines3 import DQN
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.logger import configure
from stable_baselines3.common.utils import set_random_seed

from .baselines import policies, weights
from .core import CAPITAL, SYMBOLS, Costs, MarketEnv
from .evaluator import evaluate
from .history import load, windows

BOTS = "momentum mean_reversion breakout volatility vwap relative regime multitime opening ensemble".split()
SEEDS = [11,29,47]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,value):
    path.write_text(json.dumps(value,indent=2,default=str,allow_nan=False))


def record(root,**event):
    with (root/"events.jsonl").open("a") as f:
        print(json.dumps(dict(time=pd.Timestamp.now(tz="UTC").isoformat(),**event)),file=f,flush=True)


def features(bot,bars):
    result = importlib.import_module("rl_research.bots."+bot).features(bars)
    x = result.to_numpy(dtype=np.float32)
    if not result.index.equals(bars.index) or not np.isfinite(x).all():
        raise ValueError("Invalid features for "+bot)
    return x


def replay(bars,policy,costs,path):
    rows = evaluate(bars,policy,costs)
    realized = fees = slippage = spread = traded = 0.
    entry_fees = {}
    wins = closed = 0
    for i,r in enumerate(rows):
        for s,q,p,f in r["fills"]:
            k = SYMBOLS.index(s)
            ref = bars["open",s].iat[i]
            fees += f
            slippage += abs(q)*ref*costs.slippage_bps/10000
            spread += abs(q)*ref*costs.spread_bps/20000
            traded += abs(q)*p
            if q>0:
                entry_fees[s] = f
            else:
                net = -q*(p-rows[i-1]["basis"][k])-f-entry_fees.pop(s)
                realized += net
                wins += net>0
                closed += 1
        r.update(realized=realized,unrealized=r["equity"]-CAPITAL-realized,
                 fees=fees,slippage=slippage,spread=spread,turnover=traded/CAPITAL,
                 win_rate=float(wins/closed) if closed else None)
    df = pd.DataFrame(rows)
    df.to_json(path,orient="records",date_format="iso",compression="gzip")
    if df.errors.map(bool).any():
        raise RuntimeError("Broker rejected order; see "+str(path))
    equity = df.set_index("time").equity
    daily = equity.groupby(equity.index.date).last()
    returns = pd.Series([CAPITAL,*daily]).pct_change().dropna()
    return dict(net=equity.iloc[-1]/CAPITAL-1,drawdown=(equity/equity.cummax()-1).min(),
                sharpe=returns.mean()/returns.std()*np.sqrt(252) if returns.std()>0 else None,
                turnover=traded/CAPITAL,win_rate=rows[-1]["win_rate"])


def train(root,history,steps,costs):
    root.mkdir(parents=True,exist_ok=False)
    config = dict(history=str(history.resolve()),manifest=digest(history/"manifest.json"),steps=steps,
                  seeds=SEEDS,bots=BOTS,costs=asdict(costs))
    dump(root/"config.json",config)
    bars = load(history,"train")
    pairs = list(windows(bars,1))
    if not pairs:
        raise ValueError("No complete training window")
    starts,ends = zip(*pairs)
    for bot in BOTS:
        for seed in SEEDS:
            target = root/f"{bot}-{seed}"
            target.mkdir()
            record(root,phase="train",bot=bot,seed=seed,status="started")
            try:
                x = features(bot,bars)
                env = Monitor(MarketEnv(bars,x,costs,starts,ends),str(target/"episodes"))
                set_random_seed(seed)
                model = DQN("MlpPolicy",env,seed=seed,device="cpu",buffer_size=50000,
                            learning_starts=1000,policy_kwargs=dict(net_arch=[64,64]))
                model.set_logger(configure(str(target),["csv"]))
                model.learn(steps,log_interval=1)
                model.save(target/"policy")
            except Exception:
                record(root,phase="train",bot=bot,seed=seed,status="failed",error=traceback.format_exc())
                continue
            record(root,phase="train",bot=bot,seed=seed,status="completed")


def assess(root,history,split,entries,costs,option_inputs=None):
    bars = load(history,split)
    pairs = list(windows(bars,10))
    if not pairs:
        raise ValueError("No complete evaluation windows")
    results = []
    models = {(b,s):DQN.load(root/f"{b}-{s}"/"policy.zip",device="cpu") for b,s in entries}
    for start,end in pairs:
        block = bars.iloc[start:end+1]
        day = str(block.index[0].date())
        folder = root/split/day
        folder.mkdir(parents=True,exist_ok=True)
        inputs = {b:(option_inputs(b,block) if option_inputs else features(b,block)) for b in dict.fromkeys(b for b,_ in entries)}
        closes = block["close"].loc[:,SYMBOLS].to_numpy()
        block.to_parquet(folder/"bars.parquet")
        for factor in [1,2]:
            c = replace(costs,slippage_bps=costs.slippage_bps*factor)
            decisions = {(k,0):v for k,v in policies(block).items()}
            for key,model in models.items():
                def choose(i,row,model=model,x=inputs[key[0]]):
                    if option_inputs:
                        x, target, decisions_at = x
                        if not decisions_at[i]:
                            return None
                    position = np.asarray(row["qty"])*closes[i]
                    obs = np.r_[x[i],row["cash"]/row["equity"],position/row["equity"]].astype(np.float32)
                    action = int(model.predict(obs,deterministic=True)[0])
                    return weights(target[i]*action if option_inputs else action)
                decisions[key] = choose
            for (bot,seed),decision in decisions.items():
                metrics = replay(block,decision,c,folder/f"{bot}-{seed}-{factor}.json.gz")
                results.append(dict(window=day,bot=bot,seed=seed,factor=factor,**metrics))
    df = pd.DataFrame(results)
    df.to_csv(root/f"{split}.csv",index=False)
    baseline = df[df.seed==0].pivot(index=["window","factor"],columns="bot",values="net")
    paired = df.join(baseline,on=["window","factor"])
    for b in baseline:
        paired["excess_"+b] = paired.net-paired[b]
    paired.to_csv(root/f"{split}-paired.csv",index=False)
    def q25(values):
        return values.quantile(.25)

    def q75(values):
        return values.quantile(.75)

    paired.groupby(["bot","factor"])[["net",*["excess_"+b for b in baseline]]].agg(
        ["median","min",q25,q75]).to_csv(root/f"{split}-summary.csv")
    return df


def validate(root,history,costs):
    pairs = [(b,s) for b in BOTS for s in SEEDS]
    df = assess(root,history,"validation",pairs,costs)
    freeze_selection(root,df)


def freeze_selection(root,df):
    strongest = df[df.seed==0].groupby(["factor","bot"]).net.median().groupby(level=0).idxmax()
    med = df[df.seed!=0].groupby(["window","factor","bot"]).net.median().unstack("bot")
    excess = []
    for factor,(_,baseline) in strongest.items():
        ref = df[(df.bot==baseline)&(df.factor==factor)].set_index("window").net
        excess.append(med.xs(factor,level="factor").sub(ref,axis=0).median())
    eligible = excess[0][(excess[0]>0)&(excess[1]>0)].nlargest(3)
    finalists = []
    for b in eligible.index:
        ranking = df[(df.bot==b)&(df.factor==1)].groupby("seed").net.median().sort_values(kind="stable")
        s = int(ranking.index[len(ranking)//2])
        finalists.append(dict(bot=b,seed=s,sha256=digest(root/f"{b}-{s}"/"policy.zip")))
    dump(root/"selection.json",dict(finalists=finalists,config=digest(root/"config.json")))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("phase",choices=["train","validate","test"])
    p.add_argument("run",type=Path)
    p.add_argument("--history",type=Path)
    p.add_argument("--steps",type=int,default=100000)
    for field,default in asdict(Costs()).items():
        p.add_argument("--"+field.replace("_","-"),type=float,default=default)
    args = p.parse_args()
    root = args.run
    try:
        if args.phase=="train":
            train(root,args.history,args.steps,Costs(args.spread_bps,args.slippage_bps,args.fee_bps))
            return
        config = json.loads((root/"config.json").read_text())
        history = Path(config["history"])
        if digest(history/"manifest.json")!=config["manifest"]:
            raise ValueError("History changed")
        costs = Costs(**config["costs"])
        if args.phase=="validate":
            if (root/"selection.json").exists():
                raise ValueError("Selection already frozen")
            validate(root,history,costs)
        else:
            select = json.loads((root/"selection.json").read_text())
            if digest(root/"config.json")!=select["config"]:
                raise ValueError("Configuration changed")
            entries = []
            for item in select["finalists"]:
                b,s = item["bot"],item["seed"]
                if digest(root/f"{b}-{s}"/"policy.zip")!=item["sha256"]:
                    raise ValueError("Checkpoint changed")
                entries.append((b,s))
            if entries:
                with (history/"test-consumed.lock").open("x") as lock:
                    lock.write(str(root.resolve()))
                assess(root,history,"test",entries,costs)
            else:
                record(root,phase="test",status="no finalists")
    except Exception:
        if root.is_dir():
            record(root,phase=args.phase,status="failed",error=traceback.format_exc())
        raise


if __name__=="__main__":
    main()
