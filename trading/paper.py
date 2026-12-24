from decimal import Decimal


def execute(cash, held, target, open_price):
    delta = target - held
    # Fixture assumes one cent adverse spread/slippage per unit plus one cent fee.
    cost = abs(delta) * Decimal("0.02")
    after = cash - delta * open_price - cost
    if after < 0:
        return cash, held, 0, Decimal(0), "insufficient cash"
    return after, target, delta, cost, "filled" if delta else "hold"
