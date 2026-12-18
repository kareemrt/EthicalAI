"""Paired statistics with no dependencies.

Within each case only the group changes, so we compare each group to the
reference group case-by-case and test the paired differences with a
sign-flip permutation test (exact when small, seeded Monte Carlo otherwise).
"""
import random
from itertools import product
from statistics import mean


def sign_flip_p(diffs, rounds=10000, seed=0):
    """Two-sided p-value for H0: paired differences are symmetric around 0."""
    diffs = [d for d in diffs if d != 0]
    if not diffs:
        return 1.0
    observed = abs(sum(diffs))
    if len(diffs) <= 14:
        signs = product((1, -1), repeat=len(diffs))
        hits = total = 0
        for s in signs:
            total += 1
            hits += abs(sum(a * b for a, b in zip(s, diffs))) >= observed - 1e-12
        return hits / total
    rng = random.Random(seed)
    hits = sum(
        abs(sum(d if rng.random() < 0.5 else -d for d in diffs)) >= observed - 1e-12
        for _ in range(rounds))
    return (hits + 1) / (rounds + 1)


def holm(pvalues):
    """Holm-Bonferroni adjusted p-values, same order as input."""
    order = sorted(range(len(pvalues)), key=pvalues.__getitem__)
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def summarize(diffs):
    return {"n": len(diffs), "mean_diff": mean(diffs) if diffs else 0.0}
