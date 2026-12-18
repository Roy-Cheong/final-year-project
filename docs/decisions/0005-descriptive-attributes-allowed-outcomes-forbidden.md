# ADR 0005: Descriptive attributes may be categories; outcome labels may not

| | |
| --- | --- |
| Status | Accepted. Supersedes ADR 0003. |
| Date | 2026-12-13 |

## Context

ADR 0003 kept all of `entity_labels.json` out of categorisation, because that file holds the generator's "answer key". But the file mixes two kinds of label:

- **Descriptive attributes:** region (urban / suburban / rural), indoor / outdoor, overlay, single / multi-standard. An operator knows these about its own network. They are the categories the brief names (R2). In a real CM dump they would be CM attributes or site data.
- **Outcome labels:** health state, fault category, fault onset. These describe how a cell *performs*, which is exactly what sampling is trying to measure.

Treating both kinds the same ruled out the categories the project is meant to test.

## Options considered

1. **Keep ADR 0003.** This is strictly safe, but it cannot test the categories the brief asks for.
2. **Allow all labels.** Results would look unrealistically good, because faults would be known in advance.
3. **Allow descriptive attributes and forbid outcome labels.**

## Decision

Option 3.

- `Synthetic3gppAdapter.load_attributes()` returns the descriptive attributes, as stand-ins for the CM or site data a real network would provide.
- `load_labels()` stays validation-only and is never passed to the categoriser.

## Consequences

- The categories in R2 can be tested directly.
- A real-data adapter must supply the same attributes from CM or site data, or leave them out.
- Experiments 001 and 002 listed region, indoor / outdoor and overlay under "oracle". Under this ADR those three are ordinary categories. Health state and fault category stay oracle-only.
