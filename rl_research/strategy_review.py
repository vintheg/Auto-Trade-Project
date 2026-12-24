"""Validation-only attribution for the five retained strategies."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

import pandas as pd

from .baselines import weights
from .core import CAPITAL, Costs
from .evaluator import evaluate
from .evolution import signals
from .experiment import digest
from .history import load, windows


def rule_policy(targets, decisions):
    """Accept every scheduled signal using the same next-open execution."""
    def choose(i, row):
        return weights(int(targets[i])) if decisions[i] else None
    return choose


def review(run):
    config = json.loads((run/"config.json").read_text())
    history = Path(config["history"])
    if digest(history/"manifest.json") != config["manifest"]:
        raise ValueError("History manifest differs from training")
    bars = load(history, "validation")
    bots = json.loads((run/"survivors.json").read_text())["active"]
    scores = pd.read_csv(run/"validation.csv")
    scores = scores[scores.bot.isin(bots)].groupby(["bot","window","factor"]).net.median()
    costs = Costs(**config["costs"])
    results = []
    for start, end in windows(bars,10):
        block = bars.iloc[start:end+1]
        day = str(block.index[0].date())
        for bot in bots:
            _,targets,decisions = signals(bot,block)
            for factor in (1,2):
                rows = evaluate(block,rule_policy(targets,decisions),
                                replace(costs,slippage_bps=costs.slippage_bps*factor))
                if any(r["errors"] for r in rows):
                    raise RuntimeError(f"Rejected control order for {bot} on {day}")
                raw = rows[-1]["equity"]/CAPITAL-1
                gated = scores.loc[bot,day,factor]
                results.append(dict(bot=bot,window=day,factor=factor,rule_return=raw,
                                    gated_return=gated,gate_increment=gated-raw,
                                    rule_fills=sum(len(r["fills"]) for r in rows)))
    return pd.DataFrame(results)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    review(args.run).to_csv(args.output,index=False)
