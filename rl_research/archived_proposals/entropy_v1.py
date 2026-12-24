"""Select persistent positive price directions using trailing binary entropy."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    close = bars["close"].loc[:, list(SYMBOLS)]
    change = close.diff()
    positives = change.gt(0).rolling(26, min_periods=26).sum()
    directed = change.ne(0).where(change.notna(), False).rolling(26, min_periods=26).sum()
    p = positives.div(directed.where(directed > 0)).fillna(0.5)
    interior = p.clip(1e-10, 1 - 1e-10)
    entropy = -(interior * np.log2(interior) + (1 - interior) * np.log2(1 - interior))
    score = ((2 * p - 1).clip(lower=0) * (1 - entropy)).where(directed >= 13, 0)
    scores = score.to_numpy()
    targets = np.where(scores.max(axis=1) > 0, scores.argmax(axis=1) + 1, 0)
    local = bars.index.tz_convert("America/New_York")
    slot = np.asarray((local.hour * 60 + local.minute - 570) // 5)
    features = np.column_stack((p, entropy, score, slot / 78)).astype(np.float32)
    return features, targets, (slot >= 0) & (slot < 78) & (slot % 13 == 0)
