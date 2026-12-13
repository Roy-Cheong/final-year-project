# Experiment 001: Categorisation and sampling sweep

| | |
| --- | --- |
| Date | 2026-12-13 |
| Dataset | Synthetic 4G + 5G baseline (60 cells, 20 nodes, 30 days, 15-minute ROPs) |
| Status | Exploratory. Findings feed specs for the next iteration. |

## Question

Which categorisations and sampling designs estimate network KPIs better than simple random sampling (SRS), and does anything unexpected happen when many of them are tried at once?

## Method

### Hold-out in time

- **History:** days 1–15. Designs may use this period, as an operator would use last month's data.
- **Test:** days 16–30. The full-network KPI over this period is the true value to estimate.

### KPIs

| KPI | Type | LTE counters | NR counters |
| --- | --- | --- | --- |
| RRC setup success | ratio | `RRC.ConnEstabSucc / Att` | same |
| Bearer setup success | ratio | `ERAB.EstabInitSuccNbr / AttNbr` | `QF.EstabSuccNbr / AttNbr` |
| Handover success | ratio | `HO.Intra/InterEnbOutSucc / Att` | `MM.HoExeIntra/InterSucc / Req` |
| Availability | mean | `RRU.CellUnavailableTime` | `OEU.CellUnavailableTime` |
| DL PRB utilisation | mean | `RRU.PrbTotDl` | `RRU.PrbUsedDl / PrbAvailDl` |
| DL throughput | mean | `DRB.IPThpDl` | `DRB.UEThpDl` |

The true value of a ratio KPI is the network-wide ratio, sum(num) / sum(den). The true value of a mean KPI is the average over cells.

### Categorisations (378, plus 5 per KPI)

| Family | Count | Examples |
| --- | --- | --- |
| CM | 64 | Every combination of 1–3 of: technology, power tier, sector, NR band, neighbour degree (2 or 3 bins), neighbour-graph community. Also node. |
| History | 8, plus 5 per KPI | Bins of the same KPI's history (2–5 quantiles), traffic bins, k-means on the six-KPI history profile, worst 10% as an outlier stratum |
| Oracle | 6 | Generator labels (health state, fault category, region, …). This is an upper bound only and is never usable in practice (ADR 0003). |
| Random | 300 | Random groupings into 2, 3, 4 or 6 equal groups. This is the control. |

### Designs

- Simple random sampling of cells (SRS)
- Stratified sampling with **proportional** allocation (n_h ∝ N_h) or **Neyman** allocation (n_h ∝ N_h·S_h, where S_h is computed from history only), with at least 1 cell per stratum
- Cluster sampling of whole nodes (3 cells each)
- PPS by history traffic (with replacement, Hansen–Hurwitz weights)
- Any of the above with a **history adjustment**: for ratio KPIs, R̂ × R_hist / R̂_hist (ratio estimator); for mean KPIs, ŷ − ŷ_hist + ȳ_hist (difference estimator)
- SRS of **cell × 15-minute periods** using the same share of data as n cells

### How each categorisation is scored

For each KPI, sample size n ∈ {6, 12, 18, 30}, design and categorisation:

1. Draw 1,000 samples according to the design.
2. Estimate the KPI from each sample, using weights N_h / n_h (stratified) or the design's equivalent.
3. Compute the RMSE of the 1,000 estimates against the true value.
4. Report **relative efficiency**: RE = MSE(SRS) / MSE(design), at the same n.

RE = 4 means the design reaches the accuracy of SRS with about a quarter of the sample. RE < 1 means it is worse than SRS.

A categorisation only counts as useful if it beats the **95th percentile of the random groupings**. With hundreds of candidates, some will look good by chance.

## Results (n = 12 cells unless stated)

### SRS baseline

| KPI | True value | RMSE n=6 | n=12 | n=18 | n=30 |
| --- | --- | --- | --- | --- | --- |
| RRC setup success (%) | 98.13 | 1.03 | 0.69 | 0.52 | 0.34 |
| Bearer setup success (%) | 97.80 | 1.19 | 0.76 | 0.55 | 0.37 |
| Handover success (%) | 97.81 | 1.14 | 0.75 | 0.55 | 0.38 |
| Availability (%) | 99.46 | 0.00 | 0.00 | 0.00 | 0.00 |
| PRB utilisation (%) | 34.46 | 2.16 | 1.42 | 1.11 | 0.73 |
| Throughput (Mbit/s) | 297.1 | 25.7 | 16.5 | 12.9 | 8.4 |

### Main findings

1. **Sampling time periods instead of cells: RE ≈ 1,000** for all ratio KPIs, with the same share of data. Cells differ from each other far more than one cell differs from one period to the next. A sample spread over all cells removes the dominant between-cell error.
2. **History adjustment of SRS: RE ≈ 12** for RRC, 2.7 for bearer and handover, and 1.3 for PRB and throughput. Per-cell KPIs persist from the first half of the month to the second (r ≈ 0.6–0.8). The adjustment **hurts availability (RE 0.28)**, which does not persist (r = −0.23). It only helps for KPIs that are stable over time.
3. **Most CM categorisations are no better than random groupings.** The random groupings had a median geometric-mean RE of 0.94 and a 95th percentile of 1.28, but the best reached **2.27 by chance**. Combining many CM factors makes things worse (e.g. sector + band, RE ≈ 0.6), because strata become tiny and the at-least-1-per-stratum rule distorts the allocation.
4. **Power tier is the one CM attribute that works: RE 7.8** for RRC (2.2–2.4 for bearer and handover). The 9 cells with a non-standard transmit power are exactly the 9 cells with `software_settings` faults: low power cells are faulty at about 90%, and mid power cells are degrading. **CM data can identify configuration faults.** Hardware and network faults (9 cells) do not show in CM, and they start mid-month.
5. **History-based strata beat CM strata.** Bins of the KPI's own history with Neyman allocation reach RE 6–9 for bearer and handover, against 2–3 for the best CM grouping. Combining history strata with the history adjustment gives the highest realistic RE, about 21 for RRC.
6. **Technology matters only for load.** It explains none of the spread in success rates (LTE ≈ NR), but it raises RE for PRB utilisation (2.6, and 38 at n = 30).
7. **PPS by traffic slightly hurts (RE ≈ 0.8).** Traffic is similar across cells, and drawing with replacement repeats cells. **Cluster sampling of nodes helps a little (RE ≈ 1.4).** The three cells on a node differ, so a node is a reasonably varied cluster.

### Properties of the synthetic dataset found along the way

- RRC, bearer and handover success rates are **perfectly correlated per cell** (r = 1.00), so they behave as one KPI driven by a hidden health value.
- Throughput is perfectly correlated with traffic.
- Availability is identical across cells (99.46%), so there is nothing to estimate.
- Neighbour relations never cross technologies, so graph communities are the same as technology. Neighbour degree only takes the values 2, 5 and 7.
- Bug found: `load_relations` lost every LTE relation target (fixed in `fix/relation-targets`).

## What this means for the next iteration

- Specify and implement: cell × time sampling, history-adjusted estimators, Neyman allocation, and the random-grouping baseline in the evaluator.
- Scale the search up to about 1,000 categorisations, and select on one period and confirm on another, to test whether the best categorisations still win on new data.
