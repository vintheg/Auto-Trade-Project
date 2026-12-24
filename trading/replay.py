import csv
import hashlib
import io
import json
import os
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from research.model import predict
from trading.policy import target_units
from trading.paper import execute

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/samples/demo.csv"
REPORT = ROOT / "runs/latest.json"


def replay(raw):
    cash = peak = Decimal(1000)
    held = pending = 0
    previous = last_day = None
    rows = []
    for bar in csv.DictReader(io.StringIO(raw.decode())):
        day = date.fromisoformat(bar["date"])
        opening, closing = map(Decimal, (bar["open"], bar["close"]))
        if last_day and day <= last_day:
            raise ValueError("Duplicate or unordered session")
        if any(not p.is_finite() or p <= 0 for p in (opening, closing)):
            raise ValueError("Invalid price")
        cash, held, delta, cost, status = execute(cash, held, pending, opening)
        equity = cash + held * closing
        peak = max(peak, equity)
        score = predict(previous, closing)
        pending = target_units(score)
        rows.append(dict(date=str(day), open=float(opening), close=float(closing),
                         score=float(score), next_target=pending, units=held, quantity=delta,
                         status=status, cost=float(cost), cash=float(cash), equity=float(equity),
                         drawdown_pct=float(100 * (peak - equity) / peak)))
        previous, last_day = closing, day
    if not rows:
        raise ValueError("Empty dataset")
    return dict(mode="Synthetic daily replay", model="direction-v1", initial_cash=1000,
                data_sha256=hashlib.sha256(raw).hexdigest(), sessions=rows)


def main():
    report = replay(SOURCE.read_bytes())
    REPORT.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=REPORT.parent, delete=False) as output:
        json.dump(report, output, indent=2)
    os.replace(output.name, REPORT)
    print(REPORT)


if __name__ == "__main__":
    main()
