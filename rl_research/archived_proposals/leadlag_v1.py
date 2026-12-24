"""Rolling SPY/QQQ lead-lag regression with past next-bar returns."""
import numpy as np
import pandas as pd

from ..core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    ret = np.log(close).diff().fillna(0)
    forecasts = []
    for leader in ("SPY", "QQQ"):
        previous = ret[leader].shift(1)
        # Fit lagged leader return to follower return through the prior bar.
        slope = ret.rolling(78, min_periods=26).cov(previous).shift(1)
        variance = previous.rolling(78, min_periods=26).var().shift(1)
        beta = slope.div(variance.where(variance > 1e-12), axis=0).clip(-2, 2)
        estimates = beta.mul(ret[leader], axis=0)
        estimates[leader] = 0
        forecasts.append(estimates.fillna(0))
    score = (forecasts[0] + forecasts[1]) * 5000
    target = np.where(score.max(axis=1) > 1, score.to_numpy().argmax(axis=1) + 1, 0)
    features = pd.concat([score, forecasts[0]*10000, forecasts[1]*10000], axis=1)
    local = bars.index.tz_convert("America/New_York")
    decision = np.asarray(((local.hour*60+local.minute-570)//5) % 13 == 0)
    return features.to_numpy(dtype=np.float32), target.astype(int), decision
