"""Sample-size calculation and sampling.

Sample size follows Cochran (1977) with a finite population correction:

    n0 = z^2 * p * (1 - p) / e^2
    n  = n0 / (1 + (n0 - 1) / N)

p = 0.5 is the most conservative choice (largest n).
"""

from __future__ import annotations

import math
import zlib
from statistics import NormalDist

import numpy as np

# Rounded z-values, as used in common published sample-size tables.
TABLE_Z: dict[float, float] = {90: 1.645, 95: 1.96, 99: 2.58}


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


# ---- Ratio KPIs ----------------------------------------------------------------
# A ratio KPI is R = sum(num) / sum(den) over all units (e.g. RRC successes /
# RRC attempts). Its estimate from a simple random sample of n units is
# R_hat = sum(num_s) / sum(den_s). Cochran's proportion formula does not apply
# because each unit carries a different number of attempts. Instead the
# variance of R_hat comes from the residuals d_i = num_i - R * den_i
# (Taylor linearisation, Lohr 2021, section 4.1):
#
#     Var(R_hat) ~= (1 - n/N) * S_d^2 / (n * den_mean^2)
#
# Requiring z * sqrt(Var(R_hat)) <= e and solving for n gives
#
#     n0 = z^2 * S_d^2 / (e^2 * den_mean^2)
#     n  = n0 / (1 + n0 / N)


def _ratio_parts(num, den) -> tuple[float, float, float]:
    """Return (R, S_d^2, mean den) for the given units."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    if num.shape != den.shape or num.size < 2:
        raise ValueError("num and den must have the same length (at least 2 units)")
    if den.sum() <= 0:
        raise ValueError("denominator must sum to a positive value")
    r = num.sum() / den.sum()
    resid = num - r * den
    return r, float(resid.var(ddof=1)), float(den.mean())


def ratio_sample_size(
    num,
    den,
    population: int,
    confidence: float,
    margin: float,
    z_mode: str = "table",
    min_n: int = 30,
) -> int:
    """Units needed so a ratio KPI estimate is within +/- margin at the given confidence.

    num, den:   per-unit counters from a pilot sample (or the full population
                when only checking the method)
    population: number of units in the population (N)
    margin:     allowed error in the ratio's own units, e.g. 0.01 for
                +/-1 percentage point on a success rate between 0 and 1
    min_n:      floor on n. The variance formula is a large-sample
                approximation: with very few units the confidence interval
                is too narrow and misses the true value more often than stated.
    """
    if population <= 0:
        raise ValueError("population must be positive")
    if margin <= 0:
        raise ValueError("margin must be positive")
    _, s2, den_mean = _ratio_parts(num, den)
    z = z_value(confidence, z_mode)
    n0 = z**2 * s2 / (margin**2 * den_mean**2)
    n = n0 / (1 + n0 / population)
    return int(min(population, max(min_n, 2, math.ceil(n))))


def ratio_estimate(num, den, population: int, confidence: float = 95, z_mode: str = "table") -> dict:
    """Ratio estimate from a sample, with its standard error and confidence interval."""
    r, s2, den_mean = _ratio_parts(num, den)
    n = len(np.asarray(num))
    se = math.sqrt(max(0.0, 1 - n / population) * s2 / n) / den_mean
    half = z_value(confidence, z_mode) * se
    return {"estimate": r, "se": se, "ci_low": r - half, "ci_high": r + half}


def stable_seed(*parts) -> int:
    """A random seed from any labels, the same on every run and in every process.

    Python's built-in hash() is randomised for text each time Python starts,
    so it cannot be used to seed a repeatable experiment.
    """
    return zlib.crc32("|".join(map(str, parts)).encode("utf-8"))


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
