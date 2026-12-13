# Requirements

The project brief from the industry partner, restated as requirements. Every spec links back to one or more of these.

## Functional requirements

| ID | Requirement |
| --- | --- |
| R1 | Categorise network entities, at **node level and cell level**, from Configuration Management (CM) data: nodes, cells and the relations between cells. |
| R2 | Support the kinds of category an operator would use, for example: indoor / outdoor, single-standard / multi-standard, urban / suburban / rural, number of cells per node (3 / 6 / 9), overlay / no overlay, many / few handover relations. |
| R3 | Build **populations** from the categories. |
| R4 | Sample each population as an opinion poll would: the sample size follows from a chosen **confidence level** (e.g. 99%: right 99 times out of 100) and **confidence interval** (margin of error, e.g. ±1%). |
| R5 | Calculate well-known **3GPP KPIs** (TS 28.552, TS 28.554 and the LTE equivalents) from Performance Management (PM) data covering 30 days or more, for the **entire network**. |
| R6 | For one or more populations and several confidence levels and intervals, **prove or disprove** that KPIs from a sample are as accurate as KPIs from the entire network. |

## Non-functional requirements

| ID | Requirement |
| --- | --- |
| N1 | Work with any network of the same kind of data: a new data source needs only a new adapter (ADR 0001). |
| N2 | KPI definitions are configuration, not code (ADR 0002). |
| N3 | Outcome labels (health state, faults) are never used as categorisation inputs (ADR 0005). |
| N4 | Network data never enters the repository (CI check). |

## Traceability

| Requirement | Where |
| --- | --- |
| R1, R2 | `categorise.py`, ADR 0005 |
| R3 | `populations.py` |
| R4 | `sampling.py` (Cochran, ratio estimator), ADR 0004 |
| R5 | `kpi.py`, `config/kpis.yaml` |
| R6 | Spec 003 and [Experiment 003](experiments/003-confidence-grid.md) (the main result). Experiments 001 and 002 explore beyond the brief. |
