"""Cross-sectional signals for choosing one long leg or cash."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"].astype(float)
    log_price = np.log(close.where(close > 0))
    signals = {}
    for lookback in (12, 78):
        change = log_price.diff(lookback)
        # Compare each instrument to the equal-weight log return of its peers.
        peer_mean = change.sub(change.mean(axis=1), axis=0)
        if len(close.columns) > 1:
            peer_mean *= len(close.columns) / (len(close.columns) - 1)
        rank = change.rank(axis=1, method="average")
        centered_rank = (rank - (len(close.columns) + 1) / 2) / max((len(close.columns)-1)/2, 1)
        for symbol in close:
            signals[f"{symbol}_peer_excess_{lookback}"] = peer_mean[symbol]
            signals[f"{symbol}_rank_{lookback}"] = centered_rank[symbol]
    return pd.DataFrame(signals, index=bars.index).replace([np.inf, -np.inf], 0).fillna(0)
