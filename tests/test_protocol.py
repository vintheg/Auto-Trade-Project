import os

import numpy as np
import pandas as pd
import pytest

from rl_research.core import CAPITAL, SYMBOLS
from rl_research.protocol.foundation import (
    CONFIG, ResearchEnv, apply_scaler, development, fit_scaler, objective, scenario_costs,
)


def test_protocol():
    assert CONFIG["starting_cash_usd"] == CAPITAL == 10000
    assert CONFIG["seeds"] == [11, 29, 47]
    assert CONFIG["validation"][1] < CONFIG["locked_test"][0]
    assert scenario_costs(2).impact == 2 * scenario_costs(1).impact
    assert scenario_costs(2).fee == 2 * scenario_costs(1).fee
    with pytest.raises(ValueError):
        development(None, "test")


def test_scaler_frozen_at_train_boundary():
    f = pd.DataFrame([[1, 2], [1, 4]], index=pd.date_range("2024-05-22", periods=2))
    stats = fit_scaler(f)
    np.testing.assert_equal(apply_scaler(f, *stats), [[0, -1], [0, 1]])
    future = f.set_axis(pd.date_range("2024-05-24", periods=2))
    with pytest.raises(ValueError):
        fit_scaler(future)


def test_sharpe_reward_telescopes():
    idx = pd.date_range("2024-01-02", periods=4, tz="UTC")
    bars = pd.DataFrame({(field,s):v for field,v in
                         {"open":[100]*4,"close":[100,101,99,102]}.items() for s in SYMBOLS}, index=idx)
    env = ResearchEnv(bars,bars["close"],scenario_costs(1))
    env.reset()
    rewards = [env.step(1)[1] for _ in range(3)]
    assert sum(rewards) == pytest.approx(objective(env.returns,env.worst))
    assert objective([0,0],.02) == pytest.approx(-.2)
    assert env.worst > 0


@pytest.mark.skipif(not os.environ.get("PGHOST"), reason="Compose TimescaleDB integration")
def test_schema_and_transaction():
    import psycopg

    with psycopg.connect("") as db:
        names = db.execute("select hypertable_name from timescaledb_information.hypertables").fetchall()
        assert {n for n, in names} >= {"bars","fills","positions","equity_marks"}
        db.execute("insert into data_snapshots values ('fixture','iex','split',5,'{}')")
        db.execute("insert into bars values ('fixture','SPY',now(),100,102,98,101,34)")
        with pytest.raises(psycopg.errors.CheckViolation):
            db.execute("insert into bars values ('fixture','SPY',now(),100,90,98,101,34)")
        db.rollback()
