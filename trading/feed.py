"""Capture completed TWSE sessions for one local paper account."""
import json
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from urllib.request import urlopen

from trading.replay import ROOT, simulate

URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
DB = ROOT / "runs/twse.sqlite3"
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
    DB.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS bars(day TEXT PRIMARY KEY, opening TEXT, closing TEXT, observed TEXT)")
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT opening, closing FROM bars WHERE day=?", (str(day),)).fetchone()
        values = tuple(map(str, prices))
        if old and tuple(map(Decimal, old)) != tuple(prices):
            raise ValueError("Exchange revised a captured session. Review the stored prices.")
        if not old:
            latest, = conn.execute("SELECT max(day) FROM bars").fetchone()
            if latest and str(day) < latest:
                raise ValueError("Exchange returned an older session")
            conn.execute("INSERT INTO bars VALUES (?, ?, ?, ?)", (str(day), *values, observed.isoformat()))
    return f"Checked at {observed:%Y-%m-%d %H:%M UTC}. Latest exchange session: {day}."


def paper_report():
    if not DB.exists():
        return None
    with sqlite3.connect(DB) as conn:
        rows = conn.execute("SELECT * FROM bars ORDER BY day").fetchall()
    if not rows:
        return None
    bars = [(date.fromisoformat(d), Decimal(o), Decimal(c), seen) for d, o, c, seen in rows]
    result = simulate(bars, json.dumps(rows).encode(), check_timing=True, model_id=PAPER_MODEL_ID)
    result.update(mode="TWSE daily API · forward paper", instrument="TWSE:1101", currency="NT$")
    return result


if __name__ == "__main__":
    print(capture())
