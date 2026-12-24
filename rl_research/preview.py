"""Read-only decision adapter for a completed panel from an eventual paper feed."""
import json
import math
import re

import exchange_calendars as xc
import numpy as np
import pandas as pd
from stable_baselines3 import DQN

from .core import SYMBOLS
from .experiment import digest
from .hub import STORE, rule


def inspect_decision(bars,cash,shares,as_of,seed,study_id):
    """Return a target snapshot. Caller supplies bars since its episode start and current ledger."""
    if not len(bars) or not isinstance(bars.index,pd.DatetimeIndex) or bars.index.tz is None:
        raise ValueError("A time-zone-aware completed-bar panel is required")
    now=pd.Timestamp(as_of)
    last=bars.index[-1]
    age=now-(last+pd.Timedelta(minutes=5))
    if age<pd.Timedelta(0) or age>=pd.Timedelta(minutes=5):
        raise ValueError("Incomplete or stale bar")
    cal=xc.get_calendar("XNYS")
    days=cal.sessions_in_range(bars.index[0].date(),last.date())
    if not 1<=len(days)<=10:
        raise ValueError("Supply at most ten consecutive sessions since the episode opened")
    expected=pd.DatetimeIndex([t for d in days for t in pd.date_range(cal.session_open(d),cal.session_close(d),
                                freq="5min",inclusive="left") if t<=last])
    if len(bars)!=len(expected) or not (bars.index.tz_convert("UTC")==expected).all():
        raise ValueError("Missing, duplicated or out-of-session bars")
    for name in ("open","high","low","close","volume"):
        v=bars[name].loc[:,SYMBOLS].to_numpy()
        if not np.isfinite(v).all() or ((v<0) if name=="volume" else (v<=0)).any():
            raise ValueError("Invalid OHLCV values")
    qty=np.asarray(shares,dtype=float)
    if qty.shape!=(5,) or not np.isfinite(qty).all() or (qty<0).any() or (qty%1!=0).any() or not math.isfinite(cash) or cash<0:
        raise ValueError("Invalid long-only whole-share ledger")
    if not re.fullmatch(r"[0-9a-f]{32}",study_id):
        raise ValueError("Specify a frozen hub study ID")
    parent=STORE/study_id
    if json.loads((parent/"status.json").read_text())["state"]!="complete":
        raise ValueError("Select a completed study")
    champ=json.loads((parent/"contender.json").read_text())
    if str(seed) not in champ["seeds"]:
        raise ValueError("Unknown frozen seed")
    x,target,clock=rule(champ["strategy"],bars,champ["limit"])
    receipt=dict(study=champ["id"],rule=champ["strategy"],seed=seed,bar_start=last.isoformat(),
                 completed_at=(last+pd.Timedelta(minutes=5)).isoformat(),decision_due=bool(clock[-1]))
    if not clock[-1]:
        return dict(receipt,target=None)
    mark=qty*bars["close"].loc[:,SYMBOLS].iloc[-1].to_numpy()
    equity=cash+mark.sum()
    if equity<=0:
        raise ValueError("Zero equity")
    spec=champ["seeds"][str(seed)]
    path=parent/spec["path"]
    if digest(path)!=spec["sha256"]:
        raise ValueError("Changed model checkpoint")
    obs=np.r_[x[-1],cash/equity,mark/equity].astype(np.float32)
    action=int(DQN.load(path,device="cpu").predict(obs,deterministic=True)[0])
    proposed=int(target[-1])
    return dict(receipt,checkpoint=spec["sha256"],candidate=SYMBOLS[proposed-1] if proposed else "cash",
                gate=action,target=SYMBOLS[proposed-1] if action and proposed else "cash")
