# ADR 0003: Ground-truth labels are used for validation only

| | |
| --- | --- |
| Status | Superseded by ADR 0005 |
| Date | 2026-12-13 |

## Context

The synthetic dataset includes `entity_labels.json`, which holds each cell's region, health state and fault category. Real network data will not come with these labels. If the categoriser used them, results on synthetic data would look better than anything achievable on a real network.

## Options considered

1. **Use the labels as categorisation input.** This gives better strata, but the results would not transfer to real data.
2. **Categorise from CM data only, and use the labels only to evaluate the categories.**

## Decision

Option 2. The categoriser reads only CM attributes that a real network exports, such as technology and handover relations. The labels are read only in evaluation and analysis.

## Consequences

- Results reflect what an operator could actually do.
- The labels can still show how well CM-based categories line up with true cell behaviour. On the synthetic data, most of the KPI spread comes from a few faulty cells that CM data cannot identify.
