"""Rank positive velocity and curvature of local quadratic log-price paths."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    log_prices = np.log(bars["close"].loc[:, SYMBOLS].to_numpy())
    length = 26
    x = np.linspace(-1, 0, length)
    design = np.column_stack((np.ones(length), x, x*x))
    projection = np.linalg.pinv(design)
    features = np.zeros((len(bars), 10), dtype=np.float32)
    target = np.zeros(len(bars), dtype=int)
    if len(bars) >= length:
        paths = np.lib.stride_tricks.sliding_window_view(log_prices, length, axis=0)
        paths = paths - paths[:, :, -1:]
        coeff = paths @ projection.T
        residual = paths - coeff @ design.T
        noise = np.sqrt(np.mean(residual**2, axis=-1)).clip(min=0.0001)
        velocity = np.clip(coeff[:,:,1] / noise, -20, 20)
        curvature = np.clip(2 * coeff[:,:,2] / noise, -20, 20)
        features[length-1:] = np.column_stack((velocity, curvature))
        score = np.minimum(velocity, curvature)
        target[length-1:] = np.where(score.max(axis=1)>1, score.argmax(axis=1)+1, 0)
    ny = bars.index.tz_convert("America/New_York")
    slots = np.asarray((ny.hour*60+ny.minute-570)//5)
    return features, target, slots % 13 == 0
