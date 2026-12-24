"""Offline CPU comparison. Run with pandas and scikit-learn installed."""
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from trading.archive import ARCHIVE


def main():
    bars = pd.read_csv(ARCHIVE, index_col="date")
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
            current, prior, oldest = features.iloc[test].to_numpy().T
            return (4 * current + prior - 2 * oldest) / 3
        return clone(models[name]).fit(features.iloc[train], target.iloc[train]).predict(features.iloc[test])

    errors = {}
    folds = list(TimeSeriesSplit(n_splits=4, gap=1).split(features.iloc[:split-1]))
    for name in [*models, "registered OLS"]:
        scores = [mean_absolute_error(target.iloc[test], predictions(name, train, test)) for train, test in folds]
        errors[name] = sum(scores) / len(scores)
        print(f"{name}: validation MAE {errors[name]:.4f}")
    winner = min(errors, key=errors.get)
    test = range(split, len(data))
    for name in dict.fromkeys((winner, "zero")):
        pred = predictions(name, range(split-1), test)
        print(f"{name}: final {len(test)} forecasts, MAE {mean_absolute_error(target.iloc[test], pred):.4f} TWD")


if __name__ == "__main__":
    main()
