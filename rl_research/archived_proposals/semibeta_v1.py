"""Prefer upside participation with limited downside market capture."""
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    returns = bars["close"].loc[:, SYMBOLS].pct_change(fill_method=None)
    market = returns["SPY"]
    captures = []
    for mask in (market > 0, market < 0):
        denominator = market.where(mask, 0).pow(2).rolling(78, min_periods=26).sum()
        numerator = returns.mul(market.where(mask, 0), axis=0).rolling(78, min_periods=26).sum()
        captures.append(numerator.div(denominator.where(denominator > 1e-12), axis=0).clip(-4, 4))
    up, down = captures
    scores = (up - down).fillna(-8).to_numpy()
    index = scores.argmax(axis=1)
    target = np.where(scores.max(axis=1) > 0.05, index + 1, 0)
    features = np.column_stack((up.fillna(0), down.fillna(0))).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    return features, target, slot % 13 == 0
