"""Complementary trailing signals for a single ensemble DQN."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    returns = close.pct_change(fill_method=None)
    momentum = close.pct_change(12, fill_method=None)
    low = bars["low"].rolling(24).min()
    high = bars["high"].rolling(24).max()
    volume = bars["volume"]
    mean_volume = volume.shift(1).rolling(24).mean()
    risk = returns.rolling(24).std()
    signals = {
        "risk_scaled_trend": momentum / (risk * np.sqrt(12)).where(risk > 0),
        "range_location": (close-low) / (high-low).where(high > low) - 0.5,
        "relative_strength": momentum.sub(momentum.mean(axis=1), axis=0),
        "volume_surprise": volume / mean_volume.where(mean_volume > 0) - 1,
        "bar_return": close / bars["open"].where(bars["open"] > 0) - 1,
    }
    return pd.concat(signals, axis=1).replace([np.inf, -np.inf], np.nan).fillna(0).clip(-10, 10)
