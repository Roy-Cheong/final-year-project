# Spec 004: Two-stage sampling of cells and periods

| | |
| --- | --- |
| Status | Draft |
| Iteration | 4 |
| Related | R4, R5 and R6 in [requirements](../requirements.md), ADR 0004, Experiments [001](../experiments/001-categorisation-sweep.md) and [003](../experiments/003-confidence-grid.md) |

## Goal

So far the project has sampled whole cells (every period of a few cells) or cell × 15-minute periods (a few periods from almost every cell). Experiment 001 found the second about 1,000 times more efficient for the success-rate KPIs, but did not explain why, or say what to do when reading from an extra cell has a cost.

Two-stage sampling covers both cases and everything between them:

1. Draw **m** of the N cells at random.
2. In each drawn cell, draw **b** of its M periods at random.

This spec delivers a formula for the error of any (m, b), and a planner that picks the cheapest (m, b) for a chosen confidence level and interval.

## Inputs and outputs

- **Inputs:**
  - per cell × 15-minute KPI components (`data/pm_kpis.parquet`), through `experiments/exp002/loading.py`
  - confidence level, interval, and the cost of adding a cell relative to adding a period
- **Outputs:**
  - `src/kpisampling/two_stage.py`: spread components, predicted error, planner, estimator with a confidence interval
  - `outputs/exp004/grid.parquet` and the tables printed by `experiments/exp004/analyse.py`
  - the write-up `docs/experiments/004-two-stage-sampling.md`

## Behaviour

### 1. One value per cell and period

For cell c and period t:

- **ratio KPI:** z = (num − R · den) / mean(den), the residual already used in ADR 0004
- **mean KPI:** z = y − mean(y)

The error of the KPI estimate is, to a good approximation, the error of the sample mean of z.

### 2. Split the spread in two

- **Between cells, S_b²:** the variance of the N cell averages of z. It measures how much cells differ from each other.
- **Within cells, S_w²:** the variance of z over the periods of one cell, averaged over cells. It measures how much a cell changes over time.

### 3. Predicted error

    Var = (1 − m/N) · S_b² / m   +   (1 − b/M) · S_w² / (m · b)
          (which cells we drew)      (which periods we drew)

    margin = z_conf · sqrt(Var)

- More periods per cell only shrinks the second term. **The first term is a floor that only more cells can lower.**
- b = M gives cell sampling. m = N removes the first term, which is why spreading the sample over every cell works so well.

### 4. Cheapest design

With cost = c_cell · m + c_period · m · b, the best number of periods per cell is

    b* = S_w / sqrt(S_b² − S_w²/M) · sqrt(c_cell / c_period)

and the number of cells that reaches the interval e is

    m = (S_b² + (1 − b/M) · S_w² / b) / ((e / z_conf)² + S_b² / N)

rounded up, with 1 ≤ b ≤ M and 2 ≤ m ≤ N. If S_b² ≤ S_w²/M, cells do not really differ and b = M. Because of rounding and these limits, the planner checks the whole numbers around b* and keeps the cheapest.

### 5. Estimate and confidence interval from one sample

- **Estimate:** sum(num) / sum(den) for ratio KPIs, or the mean, over the sampled cell-periods.
- **Variance:** (1 − m/N) · s_b² / m + (m/N) · (1 − b/M) · s_w² / (m · b), where s_b² is the variance of the sampled cells' averages and s_w² the average variance inside them. With b = 1, s_w² cannot be estimated and the second part is left out, which makes the interval slightly too narrow.
- **Interval:** t with m − 1 degrees of freedom, because m can be small.

### Experiment 004

- **KPIs:** RRC, bearer and handover success, PRB utilisation, throughput
- **Error formula:** m ∈ {10, 20, 30, 45, 60} × b ∈ {1, 4, 16, 96, M}, 2,000 repeats each, predicted against simulated error
- **Planner:** 90 / 95 / 99%, ±1 / 2 / 3 / 5, and cost ratios c_cell / c_period ∈ {0, 1, 10, 100, 1,000}
- **Planning data:** planned on days 1–15 and tested on days 16–30 (the realistic case), and planned on days 16–30 itself, to separate planning error from formula error
- **Comparison:** cell sampling and cell × period sampling at the same cost

## Acceptance criteria

- [ ] With b = M, the predicted variance equals the cell-sampling formula. With m = N and b = M it is 0 (tested).
- [ ] On made-up data with known S_b and S_w, the predicted error is within 5% of the simulated error (tested).
- [ ] The planner's design meets the interval according to the formula, and no whole-number design searched by brute force is cheaper (tested).
- [ ] On the dataset, predicted and simulated error agree within 10% for every KPI and (m, b) in the grid. Any exception is reported and explained.
- [ ] The write-up reports confidence-interval coverage for each m, including where it falls below the stated level.
- [ ] The write-up explains the RE ≈ 1,000 of Experiment 001 from S_b and S_w.
- [ ] Results are identical when the experiment is run twice.

## Out of scope

- Strata for cells or for time of day at either stage (a later spec)
- Choosing the sample size from a pilot in the current period (a later spec)
- Real network data

## Notes

**Early check.** An exploratory run over all 30 days gave these values, in percentage points. The experiment has to confirm them.

| KPI | S_b | S_w | b* |
| --- | --- | --- | --- |
| RRC setup success | 2.52 | 1.53 | 0.6 · sqrt(c_cell / c_period) |
| DL PRB utilisation | 3.20 | 18.14 | 5.7 · sqrt(c_cell / c_period) |

Predicted 95% interval for RRC: ±1.43 from 10 cells with all their periods (28,800 cell-periods), and ±0.19 from all 60 cells with 4 periods each (240 cell-periods).

**Known risk.** Six of the 60 cells are faulty, and 25% of random 12-cell samples contain none of them. Intervals from few cells will be too narrow, whatever the formula says.

**Open question for Ericsson.** What does sampling need to save: the number of cells that report, the volume of data moved and stored, or processing time? The answer sets c_cell / c_period. Sampling periods from every cell saves data volume and processing, but every cell still has to report.

**References:** Cochran (1977), chapter 10. Lohr (2021), chapter 5.
