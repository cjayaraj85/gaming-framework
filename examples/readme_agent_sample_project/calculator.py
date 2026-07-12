"""Small arithmetic helpers used by the sample app."""


def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""

    return left + right


def divide(numerator: float, denominator: float) -> float:
    """Return numerator divided by denominator."""

    if denominator == 0:
        raise ValueError("denominator must not be zero")
    return numerator / denominator
