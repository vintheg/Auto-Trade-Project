"""Cheap persistence-of-direction baseline for pipeline verification."""
def predict(previous, current):
    return current - previous if previous is not None else 0


def linear_forecast(moves):
    """Fit move = intercept + slope * session index and extrapolate one session."""
    from decimal import Decimal

    n = len(moves)
    if n < 2:
        raise ValueError("A line fit requires at least two observations")
    center = Decimal(n - 1) / 2
    mean = sum(moves) / n
    slope = sum((i - center) * (y - mean) for i, y in enumerate(moves)) / sum(
        (i - center) ** 2 for i in range(n)
    )
    return mean + slope * (n - center)
