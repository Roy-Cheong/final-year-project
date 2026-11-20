"""Sample-size calculation and sampling.

Sample size follows Cochran (1977) with a finite population correction:

    n0 = z^2 * p * (1 - p) / e^2
    n  = n0 / (1 + (n0 - 1) / N)

p = 0.5 is the most conservative choice (largest n).
"""

from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np

# Rounded z-values, as used in common published sample-size tables.
TABLE_Z = {90: 1.645, 95: 1.96, 99: 2.58}


def z_value(confidence: float, mode: str = "table") -> float:
    """z for a two-sided confidence level given in percent (e.g. 95)."""
    if mode == "table":
        if confidence not in TABLE_Z:
            raise ValueError(f"No table z for {confidence}%. Use mode='exact'.")
        return TABLE_Z[confidence]
    if mode == "exact":
        return NormalDist().inv_cdf(1 - (1 - confidence / 100) / 2)
    raise ValueError(f"Unknown z mode: {mode}")


def sample_size(
    population: int,
    confidence: float,
    margin: float,
    p: float = 0.5,
    z_mode: str = "table",
) -> int:
    """Required sample size for a proportion, with finite population correction.

    population: number of units in the population (N)
    confidence: confidence level in percent, e.g. 95
    margin:     margin of error as a fraction, e.g. 0.03 for +/-3%
    """
    if population <= 0:
        raise ValueError("population must be positive")
    if not 0 < margin < 1:
        raise ValueError("margin must be between 0 and 1")
    z = z_value(confidence, z_mode)
    n0 = z**2 * p * (1 - p) / margin**2
    n = n0 / (1 + (n0 - 1) / population)
    return min(population, round(n))


def simple_random_sample(ids, n: int, seed: int | None = None) -> np.ndarray:
    """Draw n unique ids without replacement."""
    rng = np.random.default_rng(seed)
    return rng.choice(np.asarray(ids), size=n, replace=False)


def stratified_sample(populations: dict[str, list], n: int, seed: int | None = None) -> np.ndarray:
    """Proportional allocation: each population gets a share of n matching its size (at least 1)."""
    rng = np.random.default_rng(seed)
    total = sum(len(ids) for ids in populations.values())
    picks = []
    for ids in populations.values():
        k = min(len(ids), max(1, round(n * len(ids) / total)))
        picks.append(rng.choice(np.asarray(ids), size=k, replace=False))
    return np.concatenate(picks)
