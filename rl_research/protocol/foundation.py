"""Frozen development partitions, transforms and episode objective."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from rl_research.core import CAPITAL, SYMBOLS, Costs, MarketEnv
from rl_research.history import load

PROTOCOL_PATH = Path(__file__).resolve().parents[2] / "stack" / "protocol.json"
CONFIG = json.loads(PROTOCOL_PATH.read_text())
PROTOCOL_ID = hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest()


def development(root: Path, split: str) -> pd.DataFrame:
    if split not in ("train", "validation"):
        raise ValueError("Only development partitions can be opened here")
    meta = json.loads((root / "manifest.json").read_text())
    expected = CONFIG["development_checksums"][split]
    part = meta["splits"][split]
    if (meta["feed"], meta["adjustment"], tuple(meta["symbols"])) != (
        CONFIG["feed"], CONFIG["adjustment"], SYMBOLS
    ) or part["sha256"] != expected or [part["start"], part["end"]] != CONFIG[split]:
        raise ValueError("History does not match the frozen protocol")
    return load(root, split)


def fit_scaler(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    start, end = CONFIG["train"]
    if frame.empty or frame.index.min().date().isoformat() < start or frame.index.max().date().isoformat() > end:
        raise ValueError("Scaler requires training dates")
    x = frame.to_numpy(dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite input")
    scale = x.std(axis=0)
    return x.mean(axis=0), np.where(scale > 1e-8, scale, 1.0)


def apply_scaler(frame: pd.DataFrame, mean: np.ndarray, scale: np.ndarray) -> np.ndarray:
    x = (frame.to_numpy(dtype=np.float64) - mean) / scale
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite features")
    return x.clip(-10, 10).astype(np.float32)


def scenario_costs(factor: int) -> Costs:
    if factor not in (1, 2):
        raise ValueError("Unknown cost scenario")
    return Costs(**{k: CONFIG[k] * factor for k in ("spread_bps", "slippage_bps", "fee_bps")})


def objective(returns: list[float], max_drawdown: float) -> float:
    sd = np.std(returns, ddof=1) if len(returns) > 1 else 0.0
    sharpe = float(np.sqrt(252) * np.mean(returns) / sd) if sd > 1e-8 else 0.0
    return sharpe - CONFIG["drawdown_penalty"] * max_drawdown


class ResearchEnv(MarketEnv):
    """Reward increments telescope to the episode score with gamma=1."""

    def reset(self, *, seed=None, options=None):
        obs, info = super().reset(seed=seed, options=options)
        self.peak = self.last_close = CAPITAL
        self.worst = self.score = 0.0
        self.returns: list[float] = []
        return obs, info

    def step(self, action):
        obs, _, terminated, truncated, info = super().step(action)
        equity = info["equity"]
        self.peak = max(equity, self.peak)
        self.worst = max(self.worst, 1 - equity / self.peak)
        idx = self.bars.index
        reward = 0.0
        if terminated or idx[self.i].date() != idx[self.i + 1].date():
            self.returns.append(equity / self.last_close - 1)
            self.last_close = equity
            score = objective(self.returns, self.worst)
            reward, self.score = score - self.score, score
        return obs, reward, terminated, truncated, info
