"""Rotate between broad exposure and a stock leading a concentrated positive move."""
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    returns = close.pct_change(fill_method=None).fillna(0)
    activity = returns.abs().rolling(13, min_periods=3).sum()
    weights = activity.div(activity.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    hhi = weights.pow(2).sum(axis=1)
    drift = returns.rolling(13, min_periods=3).sum().fillna(0)
    stock_excess = drift.iloc[:, 3:].sub(drift["SPY"], axis=0)
    leader = stock_excess.to_numpy().argmax(axis=1) + 4
    concentrated = (hhi > 0.27) & (stock_excess.max(axis=1) > 0) & (drift.iloc[:, 3:].max(axis=1) > 0)
    target = np.where(concentrated, leader, np.where(drift["SPY"] > 0, 1, 0))
    x = np.column_stack((weights, hhi, 100 * drift, 100 * stock_excess)).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    return x, target, slot % 13 == 0
