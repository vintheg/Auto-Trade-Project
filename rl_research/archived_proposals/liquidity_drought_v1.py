"""Look for participation returning after an intraday volume drought."""
import numpy as np
import pandas as pd

from ..core import SYMBOLS


def signals(bars):
    local = bars.index.tz_convert("America/New_York")
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    volume = bars["volume"].loc[:, SYMBOLS]
    usual = volume.groupby(slot).transform(
        lambda sessions: sessions.shift().rolling(12, min_periods=2).median()
    )
    relative = volume.div(usual.where(usual > 0)).clip(0, 5)
    recent = relative.groupby(local.date).transform(
        lambda session: session.shift().rolling(3, min_periods=3).mean()
    )
    rebound = (relative - recent).clip(lower=0)
    score = rebound.where((recent < 0.8) & (relative >= 1), 0)
    best = score.to_numpy().argmax(axis=1)
    target = np.where(score.max(axis=1) > 0, best + 1, 0)
    inputs = pd.concat((relative, recent, rebound), axis=1).fillna(0)
    return inputs.to_numpy(dtype=np.float32), target, slot % 13 == 0
