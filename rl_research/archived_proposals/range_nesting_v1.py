"""Long release from a two-bar nested range within the same session."""
import numpy as np
import pandas as pd

from ..core import SYMBOLS


def signals(bars):
    high = bars["high"].loc[:, SYMBOLS]
    low = bars["low"].loc[:, SYMBOLS]
    close = bars["close"].loc[:, SYMBOLS]
    local = bars.index.tz_convert("America/New_York")
    session = local.normalize()
    previous_high = high.groupby(session).shift()
    previous_low = low.groupby(session).shift()
    inside = (high <= previous_high) & (low >= previous_low)
    nested = inside & inside.groupby(session).shift(fill_value=False)
    ready = nested.groupby(session).shift(fill_value=False)
    parent_high = high.groupby(session).shift(3)
    parent_low = low.groupby(session).shift(3)
    span = (parent_high-parent_low).replace(0, np.nan)
    release = ((close-previous_high)/span).clip(-3,3)
    score = release.where(ready & (close > previous_high),0).fillna(0)
    # Keep a recent release actionable for at most one decision block.
    strength = score.groupby(session).transform(lambda s: s.rolling(13,min_periods=1).max())
    values = strength.to_numpy()
    target = np.where(values.max(axis=1)>0,values.argmax(axis=1)+1,0)
    features = pd.concat([inside,nested,release,strength],axis=1)
    x = features.fillna(0).to_numpy(dtype=np.float32)
    slot = (local.hour*60+local.minute-570)//5
    return x,target,np.asarray(slot%13==0)
