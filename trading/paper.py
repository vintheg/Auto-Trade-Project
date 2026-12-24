from decimal import Decimal


def execute(cash, held, target, open_price):
    delta = target - held
    # Fixture assumes one cent adverse spread/slippage per unit plus one cent fee.
    cost = abs(delta) * Decimal("0.02")
    after = cash - delta * open_price - cost
    if after < 0:
        return cash, held, 0, Decimal(0), "insufficient cash"
    return after, target, delta, cost, "filled" if delta else "hold"


def trade_ledger(sessions):
    """Match fills for the one-unit long/flat policy and mark any open position."""
    trades = []
    entry = None
    for bar in sessions:
        if bar["quantity"] == 1:
            entry = bar
        if entry is None:
            continue
        closed = bar["quantity"] == -1
        if closed or bar is sessions[-1]:
            entry_price = entry.get("fill_price", entry["open"])
            end = Decimal(str(bar.get("fill_price", bar["open"]) if closed else bar["close"]))
            gross = end - Decimal(str(entry_price))
            costs = Decimal(str(entry["cost"]))
            if closed:
                costs += Decimal(str(bar["cost"]))
            trades.append({"Status": "Closed" if closed else "Open",
                           "Entry date": entry["date"], "Exit / mark date": bar["date"],
                           "Entry price": entry_price, "Exit / mark price": float(end),
                           "Gross P&L": float(gross), "Costs": float(costs),
                           "Net P&L": float(gross - costs)})
            entry = None
    return trades


def expectancy(trades, limit=None):
    outcomes = [Decimal(str(t["Net P&L"])) for t in trades if t["Status"] == "Closed"]
    if limit is not None:
        outcomes = outcomes[-limit:]
    return dict(count=len(outcomes), wins=sum(x > 0 for x in outcomes),
                losses=sum(x < 0 for x in outcomes), flat=outcomes.count(0),
                mean=sum(outcomes) / len(outcomes) if outcomes else None)
