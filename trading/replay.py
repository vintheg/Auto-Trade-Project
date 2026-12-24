import argparse
import csv
from collections import deque
import hashlib
import io
import json
import os
import tempfile
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from research.registry import DEFAULT_MODEL, REGISTRY
from trading.historical import validate
from trading.paper import execute

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/samples/demo.csv"
REPORT = ROOT / "runs/latest.json"


def replay(raw, model_id=DEFAULT_MODEL):
    return simulate(legacy_bars(raw), raw, model_id=model_id)


def legacy_bars(raw):
    last_day = None
    for bar in csv.DictReader(io.StringIO(raw.decode())):
        day = date.fromisoformat(bar["date"])
        opening, closing = map(Decimal, (bar["open"], bar["close"]))
        if last_day and day <= last_day:
            raise ValueError("Duplicate or unordered session")
        if any(not p.is_finite() or p <= 0 for p in (opening, closing)):
            raise ValueError("Invalid price")
        yield day, opening, closing, None
        last_day = day


def simulate(bars, raw, check_timing=False, model_id=DEFAULT_MODEL):
    cash = peak = Decimal(1000)
    held = pending = 0
    pair = REGISTRY[model_id]
    moves = deque(maxlen=pair.window)
    rows = []
    for day, opening, closing, available in bars:
        skip = False
        if check_timing and rows:
            expected = prior_day + timedelta(days=1)
            while expected.weekday() >= 5:
                expected += timedelta(days=1)
            next_open = datetime.combine(day, time(9), timezone(timedelta(hours=8)))
            skip = expected != day or datetime.fromisoformat(prior_seen) >= next_open
        if skip:
            pending = held
        cash, held, delta, cost, status = execute(cash, held, pending, opening)
        if skip:
            status = "skipped: gap or late observation"
        prior_day, prior_seen = day, available
        equity = cash + held * closing
        peak = max(peak, equity)
        moves.append(closing - opening)
        ready = len(moves) == pair.window
        score = pair.predict(moves) if ready else Decimal(0)
        pending = pair.decide(score)
        rows.append(dict(date=str(day), available_at=available, open=float(opening), close=float(closing),
                         score=float(score), forecast_ready=ready, next_target=pending, units=held, quantity=delta,
                         status=status, cost=float(cost), cash=float(cash), equity=float(equity),
                         drawdown_pct=float(100 * (peak - equity) / peak)))
    if not rows:
        raise ValueError("Empty dataset")
    return dict(mode="Synthetic daily replay", model=model_id, model_registry=pair.metadata(), initial_cash=1000,
                data_sha256=hashlib.sha256(raw).hexdigest(), sessions=rows)


def main():
    parser = argparse.ArgumentParser(description="Replay one daily instrument.")
    parser.add_argument("--bars", type=Path)
    parser.add_argument("--calendar", type=Path)
    parser.add_argument("--as-of")
    parser.add_argument("--instrument")
    args = parser.parse_args()
    settings = (args.bars, args.calendar, args.as_of, args.instrument)
    if any(settings) and not all(settings):
        parser.error("Supply --bars, --calendar, --as-of and --instrument together")
    if args.bars:
        raw = args.bars.read_bytes()
        bars, calendar_hash = validate(raw, args.calendar.read_bytes(), args.as_of)
        report = simulate(bars, raw)
        report.update(mode="Historical CSV replay", instrument=args.instrument,
                      as_of=args.as_of, calendar_sha256=calendar_hash)
    else:
        report = replay(SOURCE.read_bytes())
    REPORT.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=REPORT.parent, delete=False) as output:
        json.dump(report, output, indent=2)
    os.replace(output.name, REPORT)
    print(REPORT)


if __name__ == "__main__":
    main()
