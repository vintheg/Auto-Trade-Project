"""Capture completed TWSE sessions for one local paper account."""
from collections import deque
import hashlib
import json
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from urllib.request import urlopen

from research.registry import REGISTRY
from trading.replay import ROOT, advance

URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
DB = ROOT / "runs/paper-journal.sqlite3"
PAPER_MODEL_ID = "ols-trend-v1"
TAIPEI = timezone(timedelta(hours=8))


def capture():
    with urlopen(URL, timeout=15) as response:
        records = json.load(response)
    observed = datetime.now(timezone.utc)
    row, = [record for record in records if record["Code"] == "1101"]
    stamp = row["Date"]
    if len(stamp) != 7 or not stamp.isdigit():
        raise ValueError("Invalid TWSE date")
    day = date(int(stamp[:3]) + 1911, int(stamp[3:5]), int(stamp[5:]))
    prices = [Decimal(row[key]) for key in ("OpeningPrice", "ClosingPrice")]
    if any(not price.is_finite() or price <= 0 for price in prices):
        raise ValueError("Invalid TWSE price")
    if datetime.combine(day, time(13, 30), TAIPEI) > observed:
        raise ValueError("Session is still open")
    record(day, *prices, observed)
    return f"Checked at {observed:%Y-%m-%d %H:%M UTC}. Latest exchange session: {day}."


def record(day, opening, closing, observed):
    """Commit the bar, forecast, fill and balance together, once per session."""
    DB.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""CREATE TABLE IF NOT EXISTS journal (
            day TEXT PRIMARY KEY, opening TEXT NOT NULL, closing TEXT NOT NULL,
            cash TEXT NOT NULL, peak TEXT NOT NULL, entry TEXT NOT NULL)""")
        old = conn.execute("SELECT opening, closing FROM journal WHERE day=?", (str(day),)).fetchone()
        if old:
            if tuple(map(Decimal, old)) != (opening, closing):
                raise ValueError("Exchange revised a committed session. Review the stored prices.")
            return
        pair = REGISTRY[PAPER_MODEL_ID]
        history = conn.execute("""SELECT day, opening, closing, cash, peak, entry
            FROM journal ORDER BY day DESC LIMIT ?""", (pair.window,)).fetchall()
        previous = None
        cash = peak = Decimal(1000)
        if history:
            latest, _, _, cash_text, peak_text, entry = history[0]
            if str(day) <= latest:
                raise ValueError("Exchange returned an older session")
            previous = json.loads(entry)
            if previous["model_registry"] != pair.metadata():
                raise ValueError("Model version changed. Start a new paper journal for the new model.")
            cash, peak = Decimal(cash_text), Decimal(peak_text)
        moves = deque((Decimal(r[2]) - Decimal(r[1]) for r in reversed(history)), maxlen=pair.window)
        bar = day, opening, closing, observed.isoformat()
        row, cash, peak = advance(bar, previous, cash, peak, moves, pair, True)
        row.update(model_registry=pair.metadata(), decision_id=f"TWSE:1101:{day}:close",
                   order_decision_id=previous["decision_id"] if previous else None,
                   fill_id=f"TWSE:1101:{day}:open" if row["quantity"] else None,
                   execution_version="daily-open-v1")
        conn.execute("INSERT INTO journal VALUES (?, ?, ?, ?, ?, ?)",
                     (str(day), str(opening), str(closing), str(cash), str(peak), json.dumps(row)))


def paper_report():
    if not DB.exists():
        return None
    with sqlite3.connect(DB) as conn:
        # A reader can arrive while the very first transaction is creating the table.
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='journal'").fetchone():
            return None
        entries = [r[0] for r in conn.execute("SELECT entry FROM journal ORDER BY day")]
    if not entries:
        return None
    rows = [json.loads(entry) for entry in entries]
    spec = rows[-1]["model_registry"]
    return dict(mode="TWSE daily API · forward paper", instrument="TWSE:1101", currency="NT$",
                model=spec["prediction"], model_registry=spec, initial_cash=1000,
                data_sha256=hashlib.sha256("\n".join(entries).encode()).hexdigest(), sessions=rows)


if __name__ == "__main__":
    print(capture())
