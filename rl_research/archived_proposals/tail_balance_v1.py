"""Select the asset with the strongest balance of upper and lower tail payoffs."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    prices = bars["close"].loc[:, SYMBOLS]
    returns = prices.pct_change(fill_method=None)
    prior = returns.shift().rolling(78, min_periods=26)
    upper = returns.gt(prior.quantile(.8)) & returns.gt(0)
    lower = returns.lt(prior.quantile(.2)) & returns.lt(0)
    gains = returns.where(upper, 0).rolling(78, min_periods=26).mean()
    losses = -returns.where(lower, 0).rolling(78, min_periods=26).mean()
    balance = ((gains-losses)/(gains+losses).replace(0,np.nan)).fillna(0)
    ready = (upper.rolling(78).sum() >= 4) & (lower.rolling(78).sum() >= 4)
    scores = balance.where(ready, -1).to_numpy()
    target = np.where(scores.max(axis=1) > .1, scores.argmax(axis=1)+1, 0)
    features = np.column_stack((balance, gains.fillna(0)*100, losses.fillna(0)*100)).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = (local.hour*60 + local.minute - 570)//5
    return features, target, np.asarray(slot % 13 == 0)
