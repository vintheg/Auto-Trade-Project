"""Buy a relative leader only while cross-sectional return dispersion compresses."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, list(SYMBOLS)]
    returns = np.log(close).diff()
    dispersion = returns.std(axis=1, ddof=0)
    recent = dispersion.rolling(6, min_periods=6).mean()
    reference = dispersion.shift(6).rolling(26, min_periods=26).mean()
    compression = recent.div(reference.where(reference > 0))
    relative = returns.sub(returns.mean(axis=1), axis=0)
    leadership = relative.rolling(13, min_periods=13).sum()
    eligible = compression.lt(0.85) & leadership.max(axis=1).gt(0)
    target = np.where(eligible, 1 + leadership.fillna(0).to_numpy().argmax(axis=1), 0)
    features = np.column_stack((compression, recent * 1000, reference * 1000, leadership * 100))
    features = np.nan_to_num(features, nan=0, posinf=0, neginf=0).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    return features, target, slot % 13 == 0
