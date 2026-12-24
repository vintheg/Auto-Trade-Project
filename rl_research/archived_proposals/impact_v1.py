"""Estimate recovery following negative signed-volume shocks using lagged responses."""
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")


def signals(bars):
    close = bars["close"].loc[:, SYMBOLS]
    opening = bars["open"].loc[:, SYMBOLS]
    volume = bars["volume"].loc[:, SYMBOLS]
    body = close.div(opening).sub(1)
    scale = volume.rolling(26, min_periods=8).mean().shift(1)
    flow = np.sign(body) * volume.div(scale.where(scale > 0)).clip(upper=6)
    response = close.pct_change(fill_method=None)
    power = flow.pow(2).rolling(78, min_periods=26).mean().shift(1)
    immediate = (body * flow).rolling(78, min_periods=26).mean().shift(1).div(power)
    subsequent = (response * flow.shift(1)).rolling(78, min_periods=26).mean().shift(1)
    recovery = -subsequent.div(power.shift(1).where(power.shift(1) > 0))
    fraction = recovery.div(immediate.where(immediate > 0)).clip(-2, 2)
    score = (-flow).clip(lower=0) * recovery.clip(lower=0)
    score = score.where(fraction > 0.1, 0).fillna(0)
    target = np.where(score.max(axis=1) > 0, 1 + score.to_numpy().argmax(axis=1), 0)
    features = np.nan_to_num(np.column_stack((flow, immediate*100, recovery*100, fraction)),
                             nan=0.0, posinf=0.0, neginf=0.0).clip(-20,20).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slot = ((local.hour*60 + local.minute - 570)//5).to_numpy()
    return features, target, slot % 13 == 0
