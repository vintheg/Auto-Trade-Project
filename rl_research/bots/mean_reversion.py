"""Causal mean-reversion features at the completed five-minute close."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"].astype(float)
    log_price = np.log(close.where(close > 0))
    signals = {}
    for length in (6, 24, 78):
        history = log_price.shift(1).rolling(length, min_periods=length)
        scale = history.std(ddof=0)
        signals[f"discount_{length}"] = (history.mean() - log_price) / scale.where(scale > 1e-10)
    # A positive score indicates losses outweigh gains in the trailing hour.
    change = log_price.diff()
    moves = change.abs().rolling(12).sum()
    signals["downside_imbalance"] = -change.rolling(12).sum() / moves.where(moves > 0)
    return pd.concat(signals, axis=1).clip(-8, 8).fillna(0).astype("float32")
