# Spec 002: Large categorisation search across time splits

| | |
| --- | --- |
| Status | Implemented |
| Iteration | 2 |
| Related | Experiment 001, ADR 0003, ADR 0004 |

## Goal

Experiment 001 tried about 80 real categorisations against one forward split (days 1–15 → 16–30). This spec pushes the search to the extreme:

- **About 1,000 real categorisations**, against 1,000 random groupings.
- **Many train/test splits.** These include non-linear ones (weekdays vs weekends, alternating weeks, day vs night), so we learn whether a good categorisation is good *in general* or only for one period.
- **A winner's-curse test.** Pick the best categorisation on one split, then confirm it on another.

## Inputs and outputs

- **Inputs:**
  - per cell × 15-minute counters for 6 KPIs (`data/pm_kpis.parquet`)
  - CM (`cm.json`)
  - generator labels (`entity_labels.json`), used only for the oracle family
- **Outputs:**
  - `outputs/exp002/results.parquet`: one row per split × KPI × n × design × categorisation
  - a summary printed by `experiments/exp002/analyse.py`
  - a write-up in `docs/experiments/002-*.md`

## Behaviour

### Time splits

Every split has a **train** set of periods, which designs and categorisations may use, and a **test** set, whose full-network KPI is the truth. They never overlap.

| Kind | Splits |
| --- | --- |
| Forward | days 1–15 → 16–30; rolling week 1 → 2, 2 → 3, 3 → 4; selection split days 1–7 → 8–15 |
| Reverse | days 16–30 → 1–15 |
| Interleaved | weeks 1+3 → 2+4 and the reverse; odd days → even days and the reverse |
| Condition | weekdays → weekends and the reverse; day (07–22h) → night (23–06h) and the reverse |
| Random | 20 random splits of the 30 days into 15 + 15 |

### Categorisation families (all built from train data and CM only, except oracle)

- **CM:** every combination of technology, power tier, sector, NR band and neighbour degree, plus node
- **CM noise:** quantile bins of CM parameters that vary at random between cells (beamwidths, reference signal power, …). These act as natural "fake" categorisations.
- **History:**
  - quantile bins (2–10) of each KPI or of traffic, over different train windows (all, the last 1, 3 or 7 train days, busy hour only)
  - KPI volatility bins
  - worst-x% outlier strata
- **Clustering:** k-means (k = 2–8, 3 seeds) on KPI profiles, hourly traffic shape and weekly shape
- **Learned:** greedy regression trees that split cells where an early part of train predicts a later part (depth 1–4, minimum leaf 3–8)
- **Hybrid:** a CM factor × history bins
- **Oracle:** generator labels, as an upper bound only
- **Random:** 1,000 random groupings into 2–8 groups

### Designs and scoring

The designs and scoring are the same as Experiment 001:

- **Designs:** SRS, stratified with proportional or Neyman allocation (each ± history adjustment), cluster by node, PPS by traffic, and SRS of cell × periods at the same share of data
- **Sample sizes:** n ∈ {6, 12, 24} cells
- **Repeats:** 500 per design
- **Score:** RE = MSE(SRS) / MSE(design) on the same split, KPI and n

## Acceptance criteria

- [x] `kpisampling.splits` builds every split above. Train and test never overlap and are never empty (tested).
- [x] `kpisampling.designs` gives allocations that sum to n, with 1 ≤ n_h ≤ N_h. Weighted estimators equal the population value for a census (tested).
- [x] At least 1,000 non-random categorisations per split. Median 1,025. The one-week and night-only splits reach 877–976 because some of their time windows coincide.
- [x] Analysis reports:
  - [x] which families beat the random 95th percentile, per split kind
  - [x] rank correlation of RE between splits
  - [x] the RE of the best categorisation from the selection split when used on the forward split (winner's curse)
  - [x] the categorisations that are robust across all splits
- [x] The full run finishes in under 15 minutes on a laptop (2 min 25 s on 16 cores).

## Out of scope

- Turning the winners into pipeline modules (later specs)
- Real network data

## Notes

Results: [Experiment 002](../experiments/002-categorisation-search.md).


Interleaved splits share conditions between train and test, such as faults that start mid-month. Comparing them with forward splits measures how much faults appearing mid-month cost.
