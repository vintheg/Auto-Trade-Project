"""Select positive market-relative intraday skew with broad upside participation."""
import numpy as np


def signals(bars):
    symbols = ["SPY", "QQQ", "IWM", "AAPL", "MSFT"]
    close = bars["close"].loc[:, symbols]
    local = bars.index.tz_convert("America/New_York")
    day = local.normalize()
    returns = close.groupby(day).pct_change(fill_method=None).fillna(0)
    residual = returns.sub(returns["SPY"], axis=0)
    squared = residual.pow(2).groupby(day).cumsum()
    cubic = residual.pow(3).groupby(day).cumsum()
    skew = cubic.div(squared.pow(1.5).where(squared > 1e-14)).fillna(0)
    upside = residual.clip(lower=0).groupby(day).cumsum()
    magnitude = residual.abs().groupby(day).cumsum()
    share = upside.div(magnitude.where(magnitude > 1e-12)).fillna(0.5)
    score = skew.where((share > 0.52) & (skew > 0), 0)
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    targets = np.where((slot >= 13) & (score.max(axis=1) > 0),
                       score.to_numpy().argmax(axis=1) + 1, 0)
    features = np.column_stack((skew, share, slot / 78)).astype(np.float32)
    return features, targets, slot % 13 == 0
