"""Detect sustained positive shifts in volatility-normalized five-minute returns."""
import numpy as np


SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    prices = bars["close"].loc[:, SYMBOLS]
    returns = np.log(prices).diff()
    past = returns.shift(1).rolling(39, min_periods=13)
    innovation = ((returns-past.mean()) / past.std().clip(lower=1e-5)).clip(-5, 5).fillna(0).to_numpy()
    state = np.zeros(len(SYMBOLS))
    active = np.zeros(len(SYMBOLS))
    evidence = np.zeros_like(innovation)
    strength = np.zeros_like(innovation)
    for i, sample in enumerate(innovation):
        state = np.maximum(0, state + sample - 0.35)
        evidence[i] = state
        triggered = state >= 4
        active = np.where(triggered, state, active * 0.90)
        strength[i] = active
        state[triggered] = 0
    leader = strength.argmax(axis=1)
    targets = np.where(strength.max(axis=1) >= 1.5, leader+1, 0)
    features = np.column_stack((innovation, evidence/4, strength/4)).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = (local.hour*60 + local.minute - 570)//5
    return features, targets, np.asarray(slot % 13 == 0)
