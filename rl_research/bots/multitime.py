"""Trend across five-minute closes, closed half hours, and prior sessions."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"].astype(float)
    sessions = close.index.normalize()
    # Anchor intervals to each regular session's opening bar, including early closes.
    sequence = close.groupby(sessions).cumcount()
    half_hour = close.loc[sequence.mod(6).eq(5)]
    session_closes = close.groupby(sessions).last()
    previous_daily_trend = session_closes.pct_change(3, fill_method=None).shift()
    daily = previous_daily_trend.reindex(sessions)
    daily.index = close.index
    result = pd.concat({
        "five_min_trend": close.pct_change(3, fill_method=None),
        "half_hour_trend": half_hour.pct_change(4, fill_method=None).reindex(close.index, method="ffill"),
        "daily_trend": daily,
    }, axis=1)
    return result.replace([np.inf, -np.inf], 0).fillna(0)
