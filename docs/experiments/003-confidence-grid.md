# Experiment 003: Is a sampled KPI as accurate as the whole network?

| | |
| --- | --- |
| Date | 2026-12-13 |
| Spec | [Spec 003](../specs/003-confidence-grid-proof.md). Answers requirement R6. |
| Code | `experiments/exp003/` (`run.py`, then `analyse.py`) |
| Scale | 42 populations × 6 KPIs × 3 confidence levels × 4 intervals × 2 sample-size methods = 6,048 grid cells, plus 1,800 stratified comparisons. 2,000 repeats per cell (300 for period units). 14 s. |

## Set-up

- **Populations:** every value of every category from the brief (R2), plus the whole network.
  - **Cell level (of 60):** technology, region, indoor / outdoor, overlay, standard mode, handover many / few
  - **Node level (of 20):** the same categories, plus cells per node. All nodes have 3 cells, so cells per node does not split this network.
  - **Cell × 15-minute periods (of 172,800):** the same cell-level populations, sampled as periods
- **Sample size:**
  - **Cochran** with p = 0.5 and the finite-population correction (the opinion-poll table)
  - **Ratio method** (ADR 0004), planned from days 1–15
- **Test:** the sampled KPI over 30 days against the population's true KPI over 30 days.
  - **Proved:** at least the confidence-level share of samples lands within ± the interval
  - **Disproved:** the Wilson upper bound of that share is below the confidence level
  - **Census:** n = N, which proves nothing about sampling

## Results

### 1. The opinion-poll method is proved at every level and interval, but at cell level it samples almost everything

| Unit | Cochran: proved | Census (n = N) | Disproved | Median share sampled when proved |
| --- | --- | --- | --- | --- |
| Cell (N ≤ 60) | 43% | 57% | **0%** | 94–98% |
| Node (N ≤ 20) | 5% | 95% | **0%** | 94% |
| Cell × period (N ≤ 172,800) | **100%** | 0% | **0%** | **0.5–12%** |

Whole network, RRC setup success, Cochran:

| Confidence | ±1 | ±2 | ±3 | ±5 |
| --- | --- | --- | --- | --- |
| **Cells** (N = 60) | | | | |
| 90% | 59 ✓ | 58 ✓ | 56 ✓ | 49 ✓ |
| 95% | 60 (census) | 59 ✓ | 57 ✓ | 52 ✓ |
| 99% | 60 (census) | 59 ✓ | 58 ✓ | 55 ✓ |
| **Cell × periods** (N = 172,800) | | | | |
| 90% | 6,510 ✓ | 1,675 ✓ | 748 ✓ | 270 ✓ |
| 95% | 9,098 ✓ | 2,368 ✓ | 1,061 ✓ | 383 ✓ |
| 99% | 15,179 ✓ | 4,062 ✓ | 1,829 ✓ | 663 ✓ |

Every sample landed within the interval: 100%, even at 90% confidence.

**Verdict for R6:**
- **Proved.** KPIs from a sample sized by confidence level and interval are as accurate as KPIs from the entire network, for every population, KPI, level and interval tested.
- On a network of 60 cells, the formula asks for 49–60 cells, so there is almost no saving.
- The same method on cell × 15-minute units proves it while using **0.4–18% of the data**. At 95% / ±3, it uses 1,061 of 172,800 periods (0.6%).

### 2. Cochran is very conservative for 3GPP KPIs

p = 0.5 assumes the worst-case spread. Real success rates sit near 98% and vary little between units, so almost every Cochran sample landed inside the interval (at least 99.3% in every grid cell), even when only 90% needed to. That has a cost: it uses 4–100× more units than needed.

### 3. The ratio method needs far fewer units, but must be planned on representative data

| | Cell units | Node units |
| --- | --- | --- |
| Median share sampled (95%, ±1 → ±5) | 42% → 8% | 40% → 20% |
| Proved / disproved | 61% / 35% | 73% / 16% |

The failures have two causes:

- **Planning period not representative.** For PRB utilisation and throughput, cells differ 2.2–2.6× more over the full 30 days than over the planning period (days 1–15), because faults start mid-month and load drifts. The ratio method therefore planned samples that were too small. Throughput was disproved in 87% of cases.
- **Very small samples.** For RRC, the spread is the same in both periods, but many planned sizes are only 2–9 units, where the large-sample approximation does not hold. This is why ADR 0004 sets a minimum of 30. That minimum is too large for populations this small.

By KPI, the ratio method was proved for RRC 80%, bearer 75%, handover 74%, PRB 56% and throughput 10%. Availability is trivially 100%, because every cell has the same value.

### 4. The brief's categories do not make the network KPI more accurate

Estimating the network KPI by stratifying over one categorisation's populations gives the same accuracy as simple random sampling of the same size:

- **RE 0.76–1.23** for every category at every unit (median ≈ 1.0)
- both designs inside the interval 100% of the time

This matches Experiment 001. Region, indoor / outdoor, overlay, standard mode and handover count do not relate to how cells perform in this dataset, so grouping by them neither helps nor hurts.

The populations are still useful for **reporting**. Each population's own KPI, such as "urban cells" or "LTE cells", was verified with the same grid. At 95% / ±1 with the ratio method, RRC was proved for 12 of 14 cell populations, using 10–17 cells each.

## Conclusions

1. **R6 is proved.** Sampling to a chosen confidence level and interval gives KPIs as accurate as the entire network, for every population, KPI, level and interval tested.
2. **The saving depends on the population size.** For 60 cells or 20 nodes, the opinion-poll formula needs nearly all of them. The saving appears with large populations, such as cell × 15-minute periods (0.4–18% of the data) or a real network with thousands of cells.
3. **Cochran's p = 0.5 is safe but wasteful** for 3GPP KPIs. The ratio method cuts the sample 3–10×, but only if planned on data that represents the measured period, and with enough units.
4. **The categories matter for reporting, not for accuracy.** Grouping by descriptive attributes does not improve the network estimate here. Categories that track performance do, such as power tier and history (Experiments 001 and 002).

## Limitations

- 60 cells and 20 nodes: cell- and node-level sampling cannot show a saving.
- Healthy cells in the synthetic data are nearly identical, so every method looks accurate.
- All nodes have 3 cells, so the "3 / 6 / 9 cells" category cannot be tested.

## Reproducibility

The first run seeded its random draws with Python's `hash()`, which gives different values for text each time Python starts, so the run could not be repeated exactly. Seeds now come from `kpisampling.sampling.stable_seed`, and two runs give identical results.

The experiment was run again with fixed seeds, and the figures above are from that run:

- Every sample size is the same as before.
- No Cochran verdict changed.
- 340 of the 6,048 verdicts (5.6%) changed, all for the ratio method. Most of these sit close to the confidence level (median gap 0.7 points). The conclusions are the same.
