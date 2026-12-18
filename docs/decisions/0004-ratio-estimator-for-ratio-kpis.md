# ADR 0004: Ratio estimator for ratio KPIs

| | |
| --- | --- |
| Status | Accepted |
| Date | 2026-12-13 |

## Context

Most 3GPP KPIs are ratios: for example, RRC setup success rate = sum(successes) / sum(attempts). The first sample-size calculator used Cochran's formula with p = 0.5. That formula is designed for estimating the share of units with some property. It ignores the data, and assumes every unit has the same weight. Cells and 15-minute periods carry very different numbers of attempts.

## Options considered

1. **Cochran with p = 0.5.** Simple and conservative, but on stable KPIs it asks for far more units than needed (about 1,061 vs 30 cell-periods on the synthetic data at 95%, ±3 points).
2. **Treat each unit's rate as a value and average it (mean estimator).** This gives a busy cell the same weight as a quiet one, so it estimates a different quantity from the network KPI.
3. **Ratio estimator with Taylor-linearised variance** (Lohr 2021, section 4.1). The sample size comes from the spread of the residuals num − R·den in a pilot sample.

## Decision

Option 3 for `ratio` KPIs. Cochran stays for `proportion` KPIs. A minimum of n = 30 is applied because the variance formula is a large-sample approximation.

## Consequences

- Sample sizes reflect how variable the KPI actually is, which is where the data saving comes from.
- A pilot sample is needed before choosing n.
- The method is checked through confidence-interval coverage in the evaluator: about 95% of intervals should contain the true value. At small n, coverage can drop below the stated level (about 90% observed at n = 30), and this is reported as a limitation.
