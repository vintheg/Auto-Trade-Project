"""Select positive curvature in returns conditional on SPY innovations."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    returns = bars["close"].loc[:, SYMBOLS].pct_change(fill_method=None).mul(100)
    spy = returns["SPY"]
    shock = spy - spy.ewm(span=13, adjust=False).mean().shift()
    square = shock.pow(2)

    def mean(values):
        return values.rolling(78, min_periods=39).mean()

    m, q = mean(shock), mean(square)
    variance = (q - m.pow(2)).clip(lower=0)
    cross = mean(shock * square) - m * q
    slope = cross.div(variance.where(variance > 1e-9))
    residual_var = mean(square.pow(2)) - q.pow(2) - slope * cross
    avg = mean(returns)
    linear_cov = mean(returns.mul(shock, axis=0)) - avg.mul(m, axis=0)
    quad_cov = mean(returns.mul(square, axis=0)) - avg.mul(q, axis=0)
    curvature = (quad_cov - linear_cov.mul(slope, axis=0)).div(
        residual_var.where(residual_var > 1e-10), axis=0)
    effect = curvature.mul(variance, axis=0).div(
        returns.rolling(78, min_periods=39).std().clip(lower=1e-6))
    effect = effect.replace([np.inf, -np.inf], 0).fillna(0).clip(-4, 4)
    scores = effect.to_numpy()
    target = np.where(scores.max(axis=1) > 0.05, 1 + scores.argmax(axis=1), 0)
    x = np.column_stack((scores, shock.fillna(0).clip(-4, 4))).astype(np.float32)
    ny = bars.index.tz_convert("America/New_York")
    slot = np.asarray((ny.hour * 60 + ny.minute - 570) // 5)
    return x, target, slot % 13 == 0
