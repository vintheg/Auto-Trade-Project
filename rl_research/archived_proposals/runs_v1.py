"""Long candidate from sign clustering below the null expected run count."""
import numpy as np


def signals(bars):
    symbols = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")
    close = bars["close"].loc[:, symbols]
    returns = np.log(close).diff()
    # Carry the last nonzero sign through unchanged prices.
    sign = np.sign(returns).replace(0, np.nan).ffill()
    window = 39
    up = (sign > 0).rolling(window).sum()
    down = window - up
    runs = 1 + (sign != sign.shift()).rolling(window - 1).sum()
    product = 2 * up * down
    expected = 1 + product / window
    variance = product * (product - window) / (window**2 * (window - 1))
    clustering = ((expected - runs) / np.sqrt(variance.where(variance > 0))).clip(-8, 8)
    drift = returns.rolling(window).sum()
    strength = clustering.where((drift > 0) & (clustering > 1), 0).fillna(0).to_numpy()
    targets = np.where(strength.max(axis=1) > 0, 1 + strength.argmax(axis=1), 0)
    features = np.column_stack((clustering.fillna(0), 100 * drift.fillna(0))).astype(np.float32)
    local = bars.index.tz_convert("America/New_York")
    slots = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    return features, targets, slots % 13 == 0
