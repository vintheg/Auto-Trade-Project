def target_units(score):
    """Single synthetic instrument, long or flat, at most one unit."""
    return int(score > 0)
