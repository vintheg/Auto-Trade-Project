"""Five-minute close observations and next-open whole-share accounting."""
from dataclasses import dataclass
import math

import gymnasium as gym
import numpy as np

SYMBOLS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")
CAPITAL = 10_000.


@dataclass(frozen=True)
class Costs:
    spread_bps: float = 2.
    slippage_bps: float = 1.
    fee_bps: float = 1.

    def __post_init__(self):
        if any(not math.isfinite(x) or not 0 <= x < 1000 for x in vars(self).values()):
            raise ValueError("Invalid cost in basis points")

    @property
    def impact(self):
        return (self.spread_bps / 2 + self.slippage_bps) / 10000

    @property
    def fee(self):
        return self.fee_bps / 10000


class MarketEnv(gym.Env):
    def __init__(self, bars, features, costs=Costs(), starts=None, ends=None):
        self.bars = bars
        self.features = np.asarray(features, dtype=np.float32)
        self.opens = bars['open'].loc[:, SYMBOLS].to_numpy()
        self.closes = bars['close'].loc[:, SYMBOLS].to_numpy()
        self.costs = costs
        self.starts = [0] if starts is None else starts
        self.ends = [len(bars)-1] if ends is None else ends
        self.action_space = gym.spaces.Discrete(6)
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (self.features.shape[1]+6,), np.float32)

    def observation(self):
        equity = self.cash + self.qty @ self.closes[self.i]
        return np.r_[self.features[self.i], self.cash/equity, self.qty*self.closes[self.i]/equity].astype(np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        j = self.np_random.integers(len(self.starts))
        self.i, self.end = self.starts[j], self.ends[j]
        self.cash, self.qty = CAPITAL, np.zeros(5, dtype=int)
        return self.observation(), {}

    def step(self, action):
        if self.i >= self.end or not self.action_space.contains(action):
            raise ValueError("Invalid step")
        return self._execute_target(action)

    def _execute_target(self, action):
        previous = self.cash + self.qty @ self.closes[self.i]
        self.i += 1
        fills = []
        for k in [*np.flatnonzero(self.qty), *([action-1] if action else [])]:
            buying = k == action-1
            if buying and self.qty[k]:
                continue
            ref = self.opens[self.i,k]
            price = ref * (1 + (1 if buying else -1)*self.costs.impact)
            delta = int(self.cash/(price*(1+self.costs.fee))) if buying else -self.qty[k]
            if delta:
                fee = abs(delta)*price*self.costs.fee
                self.cash -= delta*price + fee
                self.qty[k] += delta
                fills.append((SYMBOLS[k], int(delta), price, fee))
        equity = self.cash + self.qty @ self.closes[self.i]
        return self.observation(), np.log(equity/previous), self.i == self.end, False, dict(equity=equity, cash=self.cash, qty=self.qty.copy(), fills=fills)
