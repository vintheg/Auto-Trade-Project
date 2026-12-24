"""Validate a single-instrument daily snapshot against its supplied session schedule."""
import csv
import hashlib
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def timestamp(value):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.utcoffset() is None:
        raise ValueError("Timestamp requires an explicit UTC offset")
    return instant


def records(raw, columns):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if set(reader.fieldnames or []) != set(columns) or len(reader.fieldnames) != len(columns):
        raise ValueError(f"Expected columns: {', '.join(columns)}")
    for row in reader:
        if None in row or not all(row.values()):
            raise ValueError(f"Incomplete or extra field at line {reader.line_num}")
        yield row


def validate(raw, calendar, as_of):
    cutoff = timestamp(as_of)
    schedule = {}
    previous_close = None
    for row in records(calendar, ("date", "open_at", "close_at")):
        day = date.fromisoformat(row["date"])
        opening, closing = timestamp(row["open_at"]), timestamp(row["close_at"])
        if (opening.date() != day or closing.astimezone(opening.tzinfo).date() != day
                or opening >= closing or (previous_close and opening <= previous_close)
                or (schedule and day <= previous_day)):
            raise ValueError(f"Invalid session schedule at {day}")
        if closing > cutoff:
            raise ValueError(f"Schedule extends beyond snapshot cutoff at {day}")
        schedule[day] = opening, closing
        previous_day, previous_close = day, closing
    bars = []
    for row in records(raw, ("date", "open", "close", "available_at")):
        day = date.fromisoformat(row["date"])
        if day not in schedule or (bars and day <= bars[-1][0]):
            raise ValueError(f"Unexpected, duplicate or unordered session: {day}")
        available = timestamp(row["available_at"])
        if not schedule[day][1] <= available <= cutoff:
            raise ValueError(f"Availability outside permitted window for {day}")
        if bars and timestamp(bars[-1][3]) >= schedule[day][0]:
            raise ValueError(f"Prior close unavailable before next open on {day}")
        try:
            opening, closing = Decimal(row["open"]), Decimal(row["close"])
        except InvalidOperation as exc:
            raise ValueError(f"Invalid price at {day}") from exc
        if any(not price.is_finite() or price <= 0 for price in (opening, closing)):
            raise ValueError(f"Invalid price at {day}")
        bars.append((day, opening, closing, available.isoformat()))
    missing = schedule.keys() - {bar[0] for bar in bars}
    if missing or not bars:
        raise ValueError(f"Empty snapshot or missing scheduled sessions: {sorted(missing)}")
    return bars, hashlib.sha256(calendar).hexdigest()
