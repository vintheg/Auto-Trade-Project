"""Estimate rebound frequency after losing runs with beta-binomial shrinkage."""
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    returns = close.pct_change(fill_method=None).fillna(0).to_numpy()
    rows, assets = returns.shape
    features = np.zeros((rows, 3 * assets), dtype=np.float32)
    for k in range(assets):
        streak = 0
        attempts = np.zeros(7)
        successes = np.zeros(7)
        for i, ret in enumerate(returns[:, k]):
            if streak:
                attempts[streak] += 1
                successes[streak] += ret > 0
            streak = min(6, streak + 1) if ret < 0 else 0
            probability = (successes[streak] + 6) / (attempts[streak] + 12)
            features[i, k] = probability - 0.5
            features[i, assets + k] = streak / 6
            features[i, 2 * assets + k] = attempts[streak] / (attempts[streak] + 24)
    score = features[:, :assets] * features[:, 2 * assets:]
    targets = np.where(score.max(axis=1) > 0.015, 1 + score.argmax(axis=1), 0)
    local = bars.index.tz_convert("America/New_York")
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    return features, targets, slot % 13 == 0
