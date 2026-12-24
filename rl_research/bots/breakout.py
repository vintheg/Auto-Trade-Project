"""Breakout signals measured against completed, prior-bar price channels."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    signals = {}
    for length in (12, 78):
        high = bars["high"].shift().rolling(length).max()
        low = bars["low"].shift().rolling(length).min()
        width = (high - low).replace(0, np.nan)
        location = (close - low) / width
        # Upper edge is +1, lower edge is -1. Outside values signal a break.
        for symbol in close.columns:
            signals[f"{symbol}_channel_{length}"] = (2 * location[symbol] - 1).clip(-5, 5)
    volume = bars["volume"]
    typical = volume.shift().rolling(12).mean().replace(0, np.nan)
    surprise = np.log1p(volume.div(typical)) - np.log(2)
    for symbol in volume.columns:
        signals[f"{symbol}_volume_confirmation"] = surprise[symbol]
    return pd.DataFrame(signals, index=bars.index).replace([np.inf, -np.inf], np.nan).fillna(0.0)
