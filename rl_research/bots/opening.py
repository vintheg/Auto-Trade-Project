"""Opening half-hour range from six completed regular-session five-minute bars."""
import numpy as np
import pandas as pd


def features(bars):
    clock = bars.index.tz_convert("America/New_York")
    sessions = clock.normalize()
    minute = clock.hour * 60 + clock.minute - 570
    opening = pd.Series((minute >= 0) & (minute < 30), index=bars.index)
    high = bars["high"].where(opening, axis=0).groupby(sessions).cummax()
    low = bars["low"].where(opening, axis=0).groupby(sessions).cummin()
    high = high.groupby(sessions).ffill()
    low = low.groupby(sessions).ffill()
    count = pd.Series(opening.astype(int), index=bars.index).groupby(sessions).cumsum()
    ready = count.eq(6)
    close = bars["close"]
    signals = {
        "above_range": (close / high - 1).where(ready, axis=0),
        "below_range": (close / low - 1).where(ready, axis=0),
        "range_width": (high / low - 1).where(ready, axis=0),
    }
    result = pd.concat(signals, axis=1)
    result["range_ready", "session"] = ready.astype(float)
    return result.replace([np.inf, -np.inf], 0).fillna(0)
