"""Small, dependency-free statistics helpers.

Everything here is pure Python (``math`` only) so the audit can run anywhere,
including locked-down HR or compliance machines with no scientific stack.
"""

from math import erfc, exp, lgamma, sqrt

Z_95 = 1.959963984540054


def wilson_interval(successes, n, z=Z_95):
    """95% Wilson score interval for a proportion. Robust for small n."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def two_proportion_z(x1, n1, x2, n2):
    """Two-sided p-value for H0: p1 == p2 (pooled z-test)."""
    if n1 == 0 or n2 == 0:
        return 1.0
    pooled = (x1 + x2) / (n1 + n2)
    se = sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (x1 / n1 - x2 / n2) / se
    return erfc(abs(z) / sqrt(2))


def _log_comb(n, k):
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


def fisher_exact(a, b, c, d):
    """Two-sided Fisher exact test p-value for the 2x2 table [[a, b], [c, d]]."""
    row1, col1, total = a + b, a + c, a + b + c + d
    if total == 0:
        return 1.0
    log_denom = _log_comb(total, col1)

    def prob(x):
        return exp(_log_comb(row1, x) + _log_comb(total - row1, col1 - x) - log_denom)

    p_obs = prob(a)
    lo, hi = max(0, col1 - (total - row1)), min(row1, col1)
    p = sum(px for px in map(prob, range(lo, hi + 1)) if px <= p_obs * (1 + 1e-7))
    return min(1.0, p)


def compare_rates(x1, n1, x2, n2):
    """Pick the right test for two selection rates and return (p_value, test_name).

    Uses Fisher's exact test when any expected cell count is below 5 (where the
    normal approximation breaks down), otherwise the two-proportion z-test.
    """
    total, hits = n1 + n2, x1 + x2
    if total == 0:
        return 1.0, "none"
    expected = [n * hits / total for n in (n1, n2)] + [n * (total - hits) / total for n in (n1, n2)]
    if min(expected) < 5:
        return fisher_exact(x1, n1 - x1, x2, n2 - x2), "fisher"
    return two_proportion_z(x1, n1, x2, n2), "z"
