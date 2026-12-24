"""Score the preregistered checkpoint once on the separately reserved IEX cache."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from stable_baselines3 import DQN

from .baselines import weights
from .core import Costs, SYMBOLS
from .evaluator import evaluate
from .experiment import digest
from .history import load, windows
from .matched import comparison
from .short_study import signals


def run(history):
    protocol=json.loads(Path("dashboard/forward-study/protocol.json").read_text())
    manifest=json.loads((history/"manifest.json").read_text())
    splits=manifest["splits"]
    if (manifest["feed"]!=protocol["feed"] or splits["train"]["start"]!=protocol["reserved_start"]
        or splits["test"]["end"]!=protocol["reserved_end"] or manifest["adjustment"]!="split"):
        raise ValueError("Cache does not match the reserved dates, adjustment and feed")
    checkpoint=Path("artifacts/evolution/round-3/overnight_gate-29/policy.zip")
    if digest(checkpoint)!=protocol["checkpoint_sha256"]:
        raise ValueError("Frozen overnight checkpoint changed")
    model=DQN.load(checkpoint,device="cpu")
    out=Path("artifacts/forward-2026H1")
    out.mkdir(parents=True,exist_ok=False)
    (out/"receipt.json").write_text(json.dumps(dict(protocol=protocol,manifest=digest(history/"manifest.json"))))
    bars=pd.concat([load(history,split) for split in ("train","validation","test")])
    results=[]
    for first,last in windows(bars,10):
        block=bars.iloc[first:last+1]
        features,targets,clock=signals("overnight_gate",block)
        closes=block["close"].loc[:,SYMBOLS].to_numpy()
        def decide(i,row):
            if not clock[i]:
                return None
            obs=np.r_[features[i],row["cash"]/row["equity"],row["qty"]*closes[i]/row["equity"]].astype(np.float32)
            return weights(int(model.predict(obs,deterministic=True)[0])*targets[i])
        for factor in (1,2):
            costs=Costs(slippage_bps=factor)
            rows=evaluate(block,decide,costs)
            if any(r["errors"] for r in rows):
                raise ValueError("Rejected order in forward replay")
            results.append(dict(window=str(block.index[0].date()),factor=factor,**comparison(block,rows,costs)))
    if not results:
        raise ValueError("No complete ten-session window")
    pd.DataFrame(results).to_csv(out/"results.csv",index=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("history",type=Path)
    run(p.parse_args().history)
