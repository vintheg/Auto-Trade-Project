"""ETF exposure after the five-symbol breadth balance rises from contraction."""
import numpy as np


def signals(bars):
    close = bars["close"].loc[:, ["SPY", "QQQ", "IWM", "AAPL", "MSFT"]]
    returns = close.pct_change(fill_method=None)
    balance = (returns.gt(0).sum(axis=1) - returns.lt(0).sum(axis=1)) / 5
    fast = balance.ewm(span=6, adjust=False).mean()
    slow = balance.ewm(span=26, adjust=False).mean()
    prior_low = fast.shift(1).rolling(26, min_periods=3).min().fillna(0)
    strength = fast - prior_low
    active = (prior_low < -0.1) & (fast > 0.1) & (strength > 0.35)
    target = np.where(active, 1, 0)
    features = np.column_stack((balance, fast, slow, strength, active)).astype(np.float32)
    ny = bars.index.tz_convert("America/New_York")
    slot = (ny.hour * 60 + ny.minute - 570) // 5
    return features, target, np.asarray(slot % 13 == 0)
