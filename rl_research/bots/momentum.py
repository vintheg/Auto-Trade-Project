"""Directional persistence and volatility-scaled momentum at completed closes."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    log_price = np.log(close.where(close > 0))
    returns = log_price.diff()
    vol = returns.rolling(24, min_periods=6).std().clip(lower=1e-5)
    signals = {}
    for period in (3, 12, 36):
        momentum = log_price.diff(period) / (vol * np.sqrt(period))
        signals[f"momentum_{period}"] = momentum.clip(-8, 8)
    signals["directional_persistence"] = np.sign(returns).rolling(12).mean()
    return pd.concat(signals, axis=1).replace([np.inf, -np.inf], 0).fillna(0)
