import numpy as np
from .core import SYMBOLS


def weights(action):
    return [float(action==i+1) for i in range(5)]


def policies(bars,seed=0):
    close = bars["close"].loc[:,SYMBOLS]
    signal = (close.rolling(10).mean()/close.rolling(30).mean()-1).fillna(0).to_numpy()
    random = np.random.default_rng(seed).integers(0,6,len(bars))
    return {"cash":lambda i,row:weights(0),"buy_hold":lambda i,row:[.2]*5,
            "random":lambda i,row:weights(random[i]),
            "ma_cross":lambda i,row:weights(1+signal[i].argmax() if signal[i].max()>0 else 0)}
