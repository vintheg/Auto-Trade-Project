"""Versioned paper model and decision pairs. Add a new ID when behavior changes."""
from dataclasses import dataclass
from typing import Callable

from research.model import linear_forecast, persistence
from trading.policy import target_units


@dataclass(frozen=True)
class ModelPair:
    prediction_id: str
    decision_id: str
    window: int
    target: str
    predict: Callable
    decide: Callable

    def metadata(self):
        return dict(prediction=self.prediction_id, decision=self.decision_id,
                    window=self.window, target=self.target, stage="paper placeholder")


DEFAULT_MODEL = "ols-trend-v1"
REGISTRY = {
    DEFAULT_MODEL: ModelPair(DEFAULT_MODEL, "positive-one-unit-v1", 3,
                             "Next session close minus open", linear_forecast, target_units),
    "persistence-v1": ModelPair("persistence-v1", "positive-one-unit-v1", 1,
                                "Next session close minus open", persistence, target_units),
}
