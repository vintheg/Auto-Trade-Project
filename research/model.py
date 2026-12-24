"""Cheap persistence-of-direction baseline for pipeline verification."""
def predict(previous, current):
    return current - previous if previous is not None else 0
