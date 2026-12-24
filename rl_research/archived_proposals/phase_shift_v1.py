"""Project trailing returns onto a fixed 26-bar cycle and select its upswing."""
import numpy as np

from ..core import SYMBOLS


def signals(bars):
    prices = bars["close"].loc[:, SYMBOLS]
    returns = np.log(prices).diff().fillna(0).to_numpy()
    period = 26
    lag = np.arange(period)
    angle = 2 * np.pi * lag / period
    # Index zero in each convolution kernel multiplies the latest return.
    def projection(kernel, values=returns):
        return np.column_stack([
            np.convolve(series, kernel, mode="full")[:len(series)]
            for series in values.T
        ])

    amplitude_cos = 2 * projection(np.cos(angle)) / period
    amplitude_sin = 2 * projection(np.sin(angle)) / period
    scale = np.maximum(np.sqrt(projection(np.ones(period)/period, returns**2)), 1e-8)
    # Forecast the average cycle component over the next decision interval.
    future = 2 * np.pi * np.arange(1, 14) / period
    score = (amplitude_cos * np.cos(future).mean() - amplitude_sin * np.sin(future).mean()) / scale
    x = np.column_stack((amplitude_cos/scale, amplitude_sin/scale, score))
    x[:period] = 0
    targets = np.where(score.max(axis=1) > 0.15, score.argmax(axis=1)+1, 0)
    targets[:period] = 0
    local = bars.index.tz_convert("America/New_York")
    slot = np.asarray((local.hour*60 + local.minute - 570)//5)
    return x.astype(np.float32), targets, slot % 13 == 0
