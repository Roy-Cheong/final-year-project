# ADR 0001: Data adapters and a common data model

| | |
| --- | --- |
| Status | Accepted |
| Date | 2026-12-13 |

## Context

Development uses a synthetic 3GPP dataset (JSON configuration, gzipped NDJSON counters). The final evaluation needs real network data from the industry partner, which will arrive later and in a different format. Other operators or vendors would also export data differently. The analysis (categorisation, sampling, KPIs, evaluation) should not have to change when the data source changes.

## Options considered

1. **Read the dataset files directly in each module.** Quickest to start with, but every module would need rewriting for the real data.
2. **One conversion script per dataset into a shared file format.** This decouples the analysis, but adds a storage step and a second copy of the data.
3. **An adapter interface (`DataAdapter`) that returns tables in a common data model** (cells, relations, CM, PM). One adapter is written per source.

## Decision

Option 3. Each source implements `load_cm`, `load_cells`, `load_relations` and `load_pm`. Everything downstream works only with the common model in `kpisampling.model`.

## Consequences

- Moving to the real dataset means writing one new adapter. The analysis code and tests stay the same.
- The project can claim that the method is not tied to one vendor's format, which is part of its contribution.
- Fields outside the common model need the model to be extended, which is a deliberate change rather than a hidden one.
- There is a small cost in mapping each source to the model, such as normalising cell identifiers between LTE and NR.
