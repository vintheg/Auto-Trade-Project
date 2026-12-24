"""Causal volatility-budget signals for the long-or-flat DQN."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    returns = np.log(close.where(close > 0)).diff()
    annualizer = np.sqrt(252 * 78)
    fast = returns.rolling(12, min_periods=12).std() * annualizer
    slow = returns.rolling(78, min_periods=78).std() * annualizer
    signals = {
        "hourly_risk": fast,
        "session_risk": slow,
        "volatility_ratio": fast / slow.where(slow > 0),
        "target_fraction": (0.15 / fast.clip(lower=0.001)).clip(upper=1),
    }
    return pd.concat(signals, axis=1).replace([np.inf, -np.inf], np.nan).fillna(0)
