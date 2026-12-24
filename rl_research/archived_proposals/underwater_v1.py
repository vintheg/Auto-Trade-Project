"""Select the strongest rebound from a sustained recent drawdown."""
import numpy as np
from ..core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    peak = close.rolling(78, min_periods=1).max()
    depth = (1 - close / peak).clip(lower=0)
    trough = depth.rolling(26, min_periods=1).max()
    rebound = (trough - depth).clip(lower=0)
    occupancy = depth.gt(.002).rolling(26, min_periods=1).mean()
    score = rebound * occupancy
    # Require a sustained drawdown and room remaining below the prior high.
    score = score.where((occupancy > .5) & (depth > .001), 0)
    target = np.where(score.max(axis=1) > .0005, 1 + score.to_numpy().argmax(axis=1), 0)
    local = bars.index.tz_convert("America/New_York")
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    features = np.column_stack((100*depth, 100*rebound, occupancy))
    return np.nan_to_num(features).astype(np.float32), target, slot % 13 == 0
