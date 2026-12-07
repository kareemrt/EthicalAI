"""Small, dependency-free statistics helpers."""

from math import exp, lgamma


def _log_comb(n: int, k: int) -> float:
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact test p-value for the 2x2 table [[a, b], [c, d]].

    Exact at any sample size, so small groups are not over-flagged the way a
    normal approximation would. Sums the probability of every table with the
    same margins that is at most as likely as the observed one.
    """
    row1, row2, col1 = a + b, c + d, a + c
    n = row1 + row2
    if n == 0 or row1 == 0 or row2 == 0:
        return 1.0

    base = _log_comb(n, col1)

    def log_p(x: int) -> float:
        return _log_comb(row1, x) + _log_comb(row2, col1 - x) - base

    observed = log_p(a)
    tolerance = 1e-7  # guards against float noise when comparing equal tables
    total = sum(
        exp(lp)
        for x in range(max(0, col1 - row2), min(row1, col1) + 1)
        if (lp := log_p(x)) <= observed + tolerance
    )
    return min(1.0, total)
