# Spec 003: Prove or disprove sampled KPIs against the whole network

| | |
| --- | --- |
| Status | Implemented |
| Iteration | 3 |
| Related | R1–R6 in [requirements](../requirements.md), ADR 0004, ADR 0005 |

## Goal

Answer the project's main question (R6). For populations built from CM-style categories (R1–R3), sampled with sample sizes from a chosen confidence level and interval (R4), is the KPI from the sample as accurate as the KPI from the entire network (R5)?

## Inputs and outputs

- **Inputs:**
  - cells, relations and descriptive attributes from the adapter (ADR 0005)
  - per cell × 15-minute KPI components (`data/pm_kpis.parquet`)
- **Outputs:**
  - `outputs/exp003/grid.parquet`
  - the prove/disprove tables printed by `experiments/exp003/analyse.py`
  - the write-up `docs/experiments/003-confidence-grid.md`

## Behaviour

### Categories and populations

| Level | Categories (R2) | Rule at node level |
| --- | --- | --- |
| Cell | technology, region, indoor / outdoor, overlay, standard mode, handover relations (many / few, split at the median) | – |
| Node | technology, region, standard mode, indoor / outdoor, overlay, handover relations, cells per node | multi-standard if any cell is; indoor if most cells are; overlay if any cell has one; handover by the node's total |

Every category value is a population, e.g. "urban cells" or "multi-standard nodes". The whole network is also a population.

### Sampling units

- **Cell:** for cell-level populations. The KPI comes from the sampled cells' counters.
- **Node:** for node-level populations. Sampling a node takes all of its cells.
- **Cell × 15-minute period** (extension): the same populations, sampled as periods. A network of 60 cells is too small for cell-level sampling to save data. This unit shows the method at a scale where it can.

### Grid

- **Confidence level:** 90%, 95%, 99%
- **Confidence interval (margin):** ±1, ±2, ±3, ±5. This is in percentage points for percentage KPIs, and in percent of the value for throughput.
- **Sample size methods:**
  - **Cochran** with p = 0.5 and the finite-population correction (the opinion-poll table)
  - **Ratio**: ADR 0004, with the variance from days 1–15 as the planning data
- **KPIs:** RRC setup success, bearer setup success, handover success (3GPP ratio KPIs), DL PRB utilisation, DL throughput

### Test

For each population, unit, KPI, confidence level, interval and method:

1. N = population size. n = the sample size from the method, capped at N.
2. Draw 2,000 simple random samples of n units.
3. Compute the KPI of each sample over all 30 days, and compare it with the population's true KPI over the same 30 days.
4. Within-margin rate = the share of samples within ± the interval.
5. Verdict:
   - **proved:** the rate is at least the confidence level
   - **disproved:** the 95% Wilson upper bound of the rate is below the confidence level
   - otherwise **borderline**

   A census (n = N) is flagged, because it proves nothing about sampling.
6. Also report the share of data used (n / N) and the mean absolute error.

**Network-level estimate from populations ("one or more populations"):** stratified sampling over the populations of each categorisation, with Cochran n for the whole network and proportional allocation, compared with simple random sampling of the network.

## Acceptance criteria

- [x] `categorise_cells` and `categorise_nodes` produce every category in the table, with tests on made-up data.
- [x] `Synthetic3gppAdapter.load_attributes()` returns only descriptive attributes, never health or fault (tested).
- [x] The grid covers every population × unit × KPI × 3 levels × 4 intervals × 2 methods.
- [x] Every row has N, n, data used, within-margin rate, its Wilson interval and a verdict. Censuses are flagged.
- [x] Analysis gives:
  - [x] a headline prove/disprove table
  - [x] the data saved where proved without a census
  - [x] Cochran against ratio sample sizes
  - [x] stratified against simple random sampling for the network KPI

## Results

[Experiment 003](../experiments/003-confidence-grid.md).

## Out of scope

- History-based or learned categories (Experiment 002)
- Real network data
