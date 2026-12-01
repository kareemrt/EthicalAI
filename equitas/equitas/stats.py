"""Small, dependency-free statistics helpers.

Everything here works on counts (successes k out of trials n), which is all a
selection-rate audit needs.
"""

from __future__ import annotations

import math


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion. Stable for small n and p≈0/1."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _lchoose(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact p-value for the 2x2 table [[a, b], [c, d]]."""
    n, row1, col1 = a + b + c + d, a + b, a + c
    if n == 0:
        return 1.0
    lo, hi = max(0, col1 - (n - row1)), min(row1, col1)

    def logp(x: int) -> float:
        return _lchoose(row1, x) + _lchoose(n - row1, col1 - x) - _lchoose(n, col1)

    observed = logp(a) + 1e-9
    return min(1.0, sum(math.exp(lp) for x in range(lo, hi + 1) if (lp := logp(x)) <= observed))


def two_proportion_z(k1: int, n1: int, k2: int, n2: int) -> float:
    """Two-sided p-value of a pooled two-proportion z-test."""
    if not n1 or not n2:
        return 1.0
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return math.erfc(abs(z) / math.sqrt(2))


def compare_rates(k1: int, n1: int, k2: int, n2: int) -> float:
    """p-value for 'these two selection rates differ'.

    Uses Fisher's exact test when any expected cell count is below 5 (where the
    normal approximation is unreliable) and the z-test otherwise.
    """
    n = n1 + n2
    if n == 0:
        return 1.0
    k = k1 + k2
    expected = (n1 * k / n, n1 * (n - k) / n, n2 * k / n, n2 * (n - k) / n)
    if min(expected) < 5:
        return fisher_exact(k1, n1 - k1, k2, n2 - k2)
    return two_proportion_z(k1, n1, k2, n2)
