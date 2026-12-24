"""Persistent volume participation using signed volume from completed sessions."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    volume = bars["volume"].loc[:, SYMBOLS]
    index = bars.index.tz_convert("America/New_York")
    days = index.normalize()
    daily_close = close.groupby(days).last()
    daily_volume = volume.groupby(days).sum()
    signed = np.sign(daily_close.diff()).fillna(0) * daily_volume
    strength = signed.rolling(5, min_periods=1).sum().div(
        daily_volume.rolling(5, min_periods=1).sum().replace(0, np.nan)
    )
    persistence = np.sign(signed).rolling(3, min_periods=1).mean()
    strength = strength.shift().reindex(days).fillna(0).to_numpy()
    persistence = persistence.shift().reindex(days).fillna(0).to_numpy()
    score = np.where((strength > 0) & (persistence > 0), strength * persistence, 0)
    targets = np.where(score.max(axis=1) > 0, 1 + score.argmax(axis=1), 0)
    slot = np.asarray((index.hour * 60 + index.minute - 570) // 5)
    features = np.column_stack((strength, persistence)).astype(np.float32)
    return features, targets.astype(int), slot % 13 == 0
