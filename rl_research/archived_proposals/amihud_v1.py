"""Select a sustained improvement in an asset's own Amihud liquidity measure."""
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    dollars = bars["volume"].loc[:, SYMBOLS] * close
    impact = close.pct_change(fill_method=None).abs().div(dollars.where(dollars > 0))
    recent = impact.rolling(13, min_periods=10).mean()
    reference = impact.shift(13).rolling(78, min_periods=39).mean()
    relative = recent.div(reference.where(reference > 0))
    improvement = (1 - relative).clip(-4, 1)
    streak = improvement.gt(0).rolling(13, min_periods=13).mean()
    score = improvement.where(streak >= 0.75, 0).fillna(0).to_numpy()
    target = np.where(score.max(axis=1) > 0, score.argmax(axis=1) + 1, 0)
    features = np.column_stack((improvement.fillna(0), streak.fillna(0))).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slots = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    return features, target, slots % 13 == 0
