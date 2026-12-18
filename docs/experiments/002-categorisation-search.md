# Experiment 002: Large categorisation search across time splits

| | |
| --- | --- |
| Date | 2026-12-13 |
| Spec | [Spec 002](../specs/002-categorisation-search.md) |
| Code | `experiments/exp002/` (`run.py`, then `analyse.py`) |
| Scale | 34 time splits × about 2,000 categorisations × 6 KPIs × 3 sample sizes × 7 design variants: 3.19 million scored combinations, 500 repeats each, 2 min 25 s on 16 CPU cores |

## What was run

- **Splits (34):**
  - forward: halves, three rolling weeks, and a selection split (week 1 → days 8–15)
  - reverse halves
  - interleaved: alternating weeks, odd/even days
  - condition: weekday ↔ weekend, day ↔ night
  - 20 random 15/15 splits of the days
- **Categorisations per split:**
  - 877–1,037 unique real ones (median 1,025)
  - 5 oracle (the generator's labels)
  - 1,000 random controls

  Identical partitions are counted once. The one-week and night-only splits have fewer because some time windows coincide: in a one-week train set, "last 7 days" is the whole train set.
- **Scoring:** as in Experiment 001, RE = MSE(SRS) / MSE(design) on the same split, KPI and n. The main comparison uses Neyman-allocated stratified sampling at n = 12 cells. Availability is left out because every cell has the same value.

## Results

### 1. The random baseline works

The CM "noise" parameters (beamwidths, reference signal power, …) carry no information by construction. **Exactly 5.0% of them beat the random groupings' 95th percentile**, which is the rate expected from luck. This confirms that the random-grouping baseline separates real effects from luck.

**Luck ceiling:** the best of 1,000 random groupings reached RE 2.4–3.1 for the success-rate KPIs and about 10 for PRB utilisation. Any single categorisation below these values could be luck.

### 2. Which families beat the random baseline (% of each family, n = 12)

| Family | Forward | Reverse | Interleaved | Condition | Random |
| --- | --- | --- | --- | --- | --- |
| Clustering (k-means on history profiles) | 45 | 50 | 72 | 71 | 73 |
| Learned trees | 39 | 56 | 59 | 69 | 64 |
| History bins | 34 | 49 | 52 | 50 | 51 |
| History volatility | 24 | 49 | 53 | 48 | 55 |
| Hybrid (CM × history) | 28 | 41 | 47 | 46 | 46 |
| History outliers | 20 | 33 | 35 | 35 | 35 |
| CM | 18 | 22 | 21 | 22 | 21 |
| CM noise | 3 | 5 | 5 | 6 | 5 |

Data-driven categorisations (clustering, trees) beat CM-only ones on every kind of split. **Every family does worst on forward splits.**

### 3. Forward splits are much harder than any other kind

| Design (median RE, n = 12, RRC setup success) | Forward | Reverse | Interleaved | Condition | Random |
| --- | --- | --- | --- | --- | --- |
| SRS + history adjustment | 16 | 9.6 | 951 | 2,589 | 257 |
| Best stratification + history adjustment | 23 | 44 | 1,742 | 4,031 | 921 |
| SRS of cell × periods | 580 | 934 | 1,011 | 1,145 | 1,114 |

When train and test are mixed in time (interleaved, condition or random splits), the history adjustment looks extraordinary. **On a real forward split it is about 100× less effective.** Hardware and network faults start mid-month: a forward split has to cope with that change, while an interleaved split has those faults in both train and test. **Evaluating on non-forward splits greatly overstates performance.** This is a form of temporal leakage, and it applies to any study that tunes categorisations on past data.

For PRB utilisation and throughput, the history adjustment on the **reverse** split is much worse than SRS (RE 0.09 and 0.06). Load drifts over the month (traffic falls from week 1 to week 4), and cells drift differently, so last period's error does not predict this period's error.

Sampling cell × periods is the only design that stays strong on every kind of split, with RE ≥ 500 for the success-rate KPIs.

### 4. Do rankings carry over between splits?

Spearman correlation of the 970 categorisations' RE between splits:
- **Success-rate KPIs:** 0.78–0.90 between all kinds of split. A good categorisation is good everywhere.
- **PRB utilisation and throughput:** forward splits agree with other kinds at only 0.13–0.44. What groups load well in one period does not group it well in the next.

### 5. Winner's curse

The best categorisation was picked on the selection split (week 1 → days 8–15) and then used on the forward split (days 1–15 → 16–30):

| KPI | RE when picked | RE on the new period | Best possible on the new period |
| --- | --- | --- | --- |
| RRC (top 1) | 19.9 | 2.3 | 940 |
| Bearer (top 1) | 17.1 | 48.2 | 334 |
| PRB (top 1) | 19.3 | 2.8 | 41 |
| PRB (top 50) | 6.3 | 2.9, and only 28% still beat random | 41 |
| Throughput (top 1) | 2.6 | 1.2, which no longer beats random | 47 |

Across all pairs of fixed splits, the top 10 from an interleaved, condition or reverse split **keep only 1–3% of their RE on a forward split**. The top 10 from a forward split keep or improve theirs elsewhere (×1.0–1.6). **Select categorisations on forward splits only, and prefer robust ones over the single best.**

### 6. The most robust categorisations (beat random on every split)

| KPI | Categorisation | Splits beaten | Median RE | Worst RE |
| --- | --- | --- | --- | --- |
| RRC | power tier × RRC/bearer/HO history in 3 bins (hybrid) | 34/34 | ≈1,320 | 5.2–6.8 |
| Bearer, HO | k-means (k = 7) on success-rate history | 34/34 | 680–775 | 3.8–3.9 |
| PRB | last 7 days of PRB, traffic or throughput, 6 bins | 30/30 | ≈12.5 | 3.3–4.1 |
| Throughput | learned tree (depth 4, minimum leaf 5) | 34/34 | 60 | 1.4 |

For success rates, the winners combine **CM (power tier, which marks configuration faults) with history (which catches hardware and network faults)**. For load, the **most recent week** matters most.

### 7. Other designs

- PPS by traffic: worse than SRS on every split (RE 0.5–0.9)
- Cluster sampling of whole nodes: slightly better than SRS (RE 1.1–1.6)

## Reading the very large REs

An RE in the hundreds or thousands occurs when a categorisation puts cells into groups that are nearly identical inside. For example, the best k = 7 clustering has groups whose cells differ by 0.01–0.02 percentage points, so one cell per group is almost a census. The generator makes cells in the same health state close to copies of each other. On a real network, the same ranking of methods would be expected, with smaller gaps between them.

## Conclusions for the project

1. **Always compare with a random-grouping baseline.** With about 1,000 candidates, luck alone reaches RE ≈ 3.
2. **Evaluate on forward splits.** Interleaved and condition splits flatter every method by one or two orders of magnitude.
3. **History beats configuration, and the two combined beat either alone.** CM finds configuration faults. History finds the rest.
4. **Choose robust categorisations, not the single best.** The single best on one period can fall to luck level on the next.
5. **Sampling time periods across all cells is the most reliable design found so far.**
