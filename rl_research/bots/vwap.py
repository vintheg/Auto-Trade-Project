"""Session VWAP reversion using only completed five-minute bars."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    typical = (bars["high"] + bars["low"] + close) / 3
    volume = bars["volume"]
    dates = bars.index.normalize()
    cumulative_volume = volume.groupby(dates).cumsum().replace(0, np.nan)
    vwap = (typical * volume).groupby(dates).cumsum() / cumulative_volume
    distance = close.div(vwap).sub(1) * 100
    second_moment = (typical.pow(2) * volume).groupby(dates).cumsum() / cumulative_volume
    sigma = (second_moment - vwap.pow(2)).clip(lower=0).pow(0.5)
    standardized = (close - vwap).div(sigma.where(sigma > 1e-6 * vwap))
    frame = pd.concat({"vwap_distance_pct": distance,
                       "vwap_deviation": standardized.clip(-10, 10)}, axis=1)
    return frame.replace([np.inf, -np.inf], np.nan).fillna(0.0)
