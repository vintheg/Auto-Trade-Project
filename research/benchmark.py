"""Offline CPU comparison. Run with pandas and scikit-learn installed."""
import hashlib
import io
import json
from decimal import Decimal
from tempfile import NamedTemporaryFile

import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from research.registry import REGISTRY
from trading.archive import ARCHIVE


def main():
    raw = ARCHIVE.read_bytes()
    bars = pd.read_csv(io.BytesIO(raw), index_col="date")
    move = bars.close - bars.open
    data = pd.concat([move, move.shift(1), move.shift(2), move.shift(-1)], axis=1).dropna()
    features, target = data.iloc[:, :3], data.iloc[:, 3]
    split = int(len(data) * 0.8)
    models = {"zero": DummyRegressor(strategy="constant", constant=0),
              "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1)),
              "shallow boosting": GradientBoostingRegressor(n_estimators=40, max_depth=2,
                                                            min_samples_leaf=10, random_state=0)}
    def predictions(name, train, test):
        if name == "registered OLS":
            forecast = REGISTRY["ols-trend-v1"].predict
            return [float(forecast([Decimal(str(v)) for v in row[::-1]]))
                    for row in features.iloc[test].to_numpy()]
        return clone(models[name]).fit(features.iloc[train], target.iloc[train]).predict(features.iloc[test])

    errors = {}
    folds = list(TimeSeriesSplit(n_splits=4, gap=1).split(features.iloc[:split-1]))
    for name in [*models, "registered OLS"]:
        scores = [mean_absolute_error(target.iloc[test], predictions(name, train, test)) for train, test in folds]
        errors[name] = sum(scores) / len(scores)
        print(f"{name}: validation MAE {errors[name]:.4f}")
    winner = min(errors, key=errors.get)
    test = range(split, len(data))
    holdout = {}
    for name in dict.fromkeys((winner, "zero")):
        pred = predictions(name, range(split-1), test)
        holdout[name] = mean_absolute_error(target.iloc[test], pred)
        print(f"{name}: final {len(test)} forecasts, MAE {holdout[name]:.4f} TWD")
    record = dict(data_sha256=hashlib.sha256(raw).hexdigest(), prediction_target="next close minus open",
                  validation_mae_twd=errors, selected=winner, holdout_mae_twd=holdout,
                  holdout_forecasts=len(test), first_holdout_signal=data.index[split],
                  last_holdout_signal=data.index[-1], folds=len(folds), gap_sessions=1)
    with NamedTemporaryFile(mode="w", prefix="benchmark-", suffix=".json",
                            dir=ARCHIVE.parent, delete=False) as output:
        json.dump(record, output, indent=2)
    print(f"Research record: {output.name}")


if __name__ == "__main__":
    main()
