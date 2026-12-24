"""Use prior sessions to estimate how often opening-block moves reverse by clock slot."""
import numpy as np
import pandas as pd

from .core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    local = bars.index.tz_convert("America/New_York")
    day = pd.Index(local.date)
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    origin = close.groupby(day).shift(13)
    previous = close.groupby(day).shift(26)
    lagged = origin.div(previous).sub(1)
    realized = close.div(origin).sub(1)
    # A block outcome is recorded on its completion bar. At slot s the
    # history for blocks beginning at s comes from prior sessions only.
    reversal = realized.where(lagged < 0)
    history = reversal.groupby(slot).transform(lambda x: x.rolling(20, min_periods=2).mean())
    by_slot = {}
    expected = np.zeros(close.shape)
    for i, (s, observed) in enumerate(zip(slot, history.to_numpy())):
        expected[i] = by_slot.get(s, 0)
        if s >= 13:
            by_slot[s-13] = np.nan_to_num(observed)
    recent = close.div(origin).sub(1).fillna(0).to_numpy()
    scores = np.where(recent < 0, expected, 0)
    targets = np.where(scores.max(axis=1)>0, scores.argmax(axis=1)+1, 0)
    features = np.column_stack((recent, expected)).astype(np.float32)
    return features, targets, slot % 13 == 0
