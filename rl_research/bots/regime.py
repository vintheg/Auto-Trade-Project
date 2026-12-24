"""Causal market regime and regime-conditioned asset signals."""
import numpy as np
import pandas as pd


def features(bars):
    close = bars["close"]
    returns = np.log(close.where(close > 0)).diff()
    market = returns.mean(axis=1)
    fast_vol = market.rolling(12, min_periods=4).std()
    slow_vol = market.rolling(78, min_periods=12).std()
    stress = fast_vol.div(slow_vol.where(slow_vol > 0))
    drift = market.rolling(30, min_periods=10).mean()
    trend = drift.div(slow_vol.where(slow_vol > 0)) * np.sqrt(30)
    risk_on = (trend > 0) & (stress <= 1.5)
    asset_vol = returns.rolling(30, min_periods=10).std()
    strength = returns.rolling(12, min_periods=4).mean().div(asset_vol.where(asset_vol > 0))
    signal = strength.mul(risk_on.astype(float), axis=0).add_prefix("risk_on_strength_")
    signal["market_trend"] = trend
    signal["volatility_ratio"] = stress
    signal["risk_on"] = risk_on.astype(float)
    signal["market_breadth"] = (returns.rolling(12, min_periods=4).sum() > 0).mean(axis=1)
    return signal.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-10, 10)
