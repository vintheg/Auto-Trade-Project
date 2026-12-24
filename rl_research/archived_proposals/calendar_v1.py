"""Calendar-only SPY exposure gate. All inputs are known at decision time."""
import numpy as np


def signals(bars):
    local = bars.index.tz_convert("America/New_York")
    weekday = local.dayofweek.to_numpy()
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    # One-hot weekdays allow the policy to learn a separate exposure preference
    # for each trading day without imposing an ordering on the weekdays.
    weekdays = weekday[:, None] == np.arange(5)
    phase = 2 * np.pi * slot / 78
    features = np.column_stack((weekdays, np.sin(phase), np.cos(phase))).astype(np.float32)
    target = np.ones(len(bars), dtype=np.int64)  # Cash or SPY via the DQN gate.
    return features, target, slot % 13 == 0
