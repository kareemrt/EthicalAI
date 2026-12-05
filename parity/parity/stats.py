"""Small, dependency-free statistics used by the audit.

Only two tools are needed to judge a selection rate honestly:

* a confidence interval, so a rate from 12 people isn't read like a rate from 12,000
* an exact significance test, so a low impact ratio caused by noise isn't called bias
"""

from math import exp, lgamma, sqrt


def _log_choose(n: int, k: int) -> float:
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact p-value for the 2x2 table [[a, b], [c, d]].

    Rows are groups, columns are (selected, not selected). Sums the probability
    of every table with the same margins that is at most as likely as the one
    observed. Exact for any sample size, so it stays valid for small groups
    where a z-test would mislead.
    """
    row1, col1, total = a + b, a + c, a + b + c + d
    if total == 0 or row1 in (0, total) or col1 in (0, total):
        return 1.0

    def log_p(k: int) -> float:  # hypergeometric log-probability of a == k
        return _log_choose(col1, k) + _log_choose(total - col1, row1 - k) - _log_choose(total, row1)

    observed = log_p(a) + 1e-7  # relative tolerance for float ties
    lo, hi = max(0, row1 - (total - col1)), min(row1, col1)
    p = sum(exp(lp) for k in range(lo, hi + 1) if (lp := log_p(k)) <= observed)
    return min(1.0, p)


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion (well-behaved near 0 and 1)."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))
