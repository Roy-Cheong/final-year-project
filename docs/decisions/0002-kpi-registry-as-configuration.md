# ADR 0002: KPI definitions as configuration

| | |
| --- | --- |
| Status | Accepted |
| Date | 2026-12-13 |

## Context

KPIs are formulas over PM counters, defined by 3GPP (TS 28.554, TS 32.450). Counter names can differ between releases and vendors. The project needs several KPIs (accessibility, mobility, availability), and each KPI type needs a different estimator.

## Options considered

1. **Hard-code each KPI as a Python function.** Simple, but adding a KPI or changing a counter name means a code change.
2. **A KPI registry in YAML (`config/kpis.yaml`)** that gives each KPI's counters, type and references.

## Decision

Option 2. Each entry declares a `type` (`ratio`, `proportion` or `mean`), and the type decides which sample-size method and estimator are used.

## Consequences

- Adding a KPI, or mapping a vendor's counter names, is a configuration change.
- The registry documents each KPI with its 3GPP reference.
- KPIs that cannot be written as num/den, a proportion or a mean would need a new type in code.
