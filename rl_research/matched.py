"""Exact conditional randomization diagnostic for the frozen overnight SPY gate."""
import gzip
from itertools import combinations, product
import json
from pathlib import Path
from collections import defaultdict
import zipfile

import numpy as np
import pandas as pd

from .core import CAPITAL, Costs
from .history import load, windows
from .short_study import signals


def schedules(keys, accepted):
    groups = defaultdict(list)
    for i,key in enumerate(keys):
        groups[key].append(i)
    choices = [combinations(ids,sum(i in accepted for i in ids)) for ids in groups.values()]
    for picks in product(*choices):
        yield sorted(i for group in picks for i in group)


def comparison(block, rows, costs):
    _,targets,clock = signals("overnight_gate",block)
    decisions = np.flatnonzero(clock)
    prices = block["open","SPY"].to_numpy()
    keys,opportunities,accepted = [],[],[]
    for j,i in enumerate(decisions):
        if not targets[i] or i+1>=len(block):
            continue
        start=i+1
        exit_at=decisions[j+1]+1 if j+1<len(decisions) else len(block)
        terminal=exit_at>=len(block)
        end_time=block.index[-1]+pd.Timedelta(minutes=5) if terminal else block.index[exit_at]
        if rows[start]["qty"][0]>0:
            accepted.append(len(keys))
        keys.append((exit_at-start,end_time-block.index[start],terminal,block.index[start].tz_convert("America/New_York").time()))
        enter=prices[start]*(1+costs.impact)*(1+costs.fee)
        leave=block["close","SPY"].iloc[-1] if terminal else prices[exit_at]*(1-costs.impact)*(1-costs.fee)
        opportunities.append((enter,leave))

    def pnl(picks):
        cash=CAPITAL
        for i in picks:
            entry,exit_value=opportunities[i]
            cash+=int(cash/entry)*(exit_value-entry)
        return cash/CAPITAL-1

    actual=rows[-1]["equity"]/CAPITAL-1
    if not np.isclose(pnl(accepted),actual,atol=1e-9,rtol=0):
        raise ValueError("Matched ledger does not reconcile with the independent broker")
    controls=np.array([pnl(picks) for picks in schedules(keys,accepted)])
    return dict(accepted=len(accepted),schedules=len(controls),policy=actual,
                control_mean=controls.mean(),increment=actual-controls.mean(),
                control_low=controls.min(),control_high=controls.max())


def development():
    root=Path("dashboard/studies/round-3")
    history=Path("artifacts/history/2022-01-03_2025-12-31_iex")
    bars=load(history,"validation")
    results=[]
    for first,last in windows(bars,10):
        block=bars.iloc[first:last+1]
        day=str(block.index[0].date())
        with zipfile.ZipFile(root/f"validation-{day}.zip") as archive:
            for factor in (1,2):
                rows=json.loads(gzip.decompress(archive.read(f"overnight_gate-29-{factor}.json.gz")))
                results.append(dict(window=day,factor=factor,**comparison(block,rows,Costs(slippage_bps=factor))))
    return pd.DataFrame(results)


if __name__=="__main__":
    development().to_csv("dashboard/forward-study/development.csv",index=False)
