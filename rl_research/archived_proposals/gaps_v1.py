"""Long-only recovery of opening discounts to the previous observed session close."""
import numpy as np
import pandas as pd


def signals(bars):
    symbols = ["SPY", "QQQ", "IWM", "AAPL", "MSFT"]
    close = bars["close"].loc[:, symbols]
    opening = bars["open"].loc[:, symbols]
    local = bars.index.tz_convert("America/New_York")
    day = pd.Index(local.date)
    first = opening.groupby(day).transform("first")
    previous = close.groupby(day).last().shift().reindex(day)
    previous.index = close.index
    gap = first.div(previous).sub(1)
    remaining = previous.div(close).sub(1)
    recovery = close.div(first).sub(1)
    score = remaining.where((gap < 0) & (recovery > 0), 0).fillna(0)
    target = np.where(score.max(axis=1) > 0, score.to_numpy().argmax(axis=1) + 1, 0)
    inputs = pd.concat([gap, remaining, recovery], axis=1)
    features = inputs.replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy(dtype=np.float32)
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    return features, target, slot % 13 == 0
