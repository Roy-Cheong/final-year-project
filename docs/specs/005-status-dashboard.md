# Spec 005: Status dashboard

| | |
| --- | --- |
| Status | Implemented |
| Iteration | 4 |
| Related | R6 and N4 in [requirements](../requirements.md), Experiments [001](../experiments/001-categorisation-sweep.md), [002](../experiments/002-categorisation-search.md) and [003](../experiments/003-confidence-grid.md), [Spec 004](004-two-stage-sampling.md) |

## Goal

Give the supervisor and the industry partner one page that explains the project in a meeting: what it is, what has been tested, what is lacking and what should improve next. It also lists the questions that need an answer from Ericsson.

## Inputs and outputs

- **Inputs:**
  - `outputs/exp003/grid.parquet`
  - the results in the Experiment 001 and 002 write-ups
  - the dataset, for the early checks
- **Outputs:**
  - `dashboard/data.js`, written by `dashboard/build.py`
  - `dashboard/index.html`, which draws it

## Behaviour

- The page opens straight from a file, with no server, internet connection or installation.
- Every result is read from `data.js`, so a rebuild updates the charts and the numbers in the text.
- The reader can change the confidence level and margin and see how many cells or cell-periods are needed.
- Results that are not yet a written-up experiment are labelled "early check".
- The page works on a phone, on a wide screen, and in light and dark mode.

### Early checks

`build.py` calculates four things that no experiment covers yet:

| Check | Result |
| --- | --- |
| Interval coverage from 12 cells | A 95% interval contains the true KPI 60–81% of the time |
| Two-stage margin for RRC (formula in Spec 004) | ±1.43 points from 10 full cells, ±0.19 from 60 cells with 4 periods each |
| Throughput at 95% / ±1%, planned on 300 current periods | Within the margin 93% of the time, against 73% when planned on days 1–15 |
| PRB utilisation, periods grouped by hour of day | About 1.8 times fewer periods for the same accuracy |

They show where to look next. They are not evidence for the paper until an experiment confirms them.

## Acceptance criteria

- [x] Every number quoted through a data mark exists in `data.js` (tested).
- [x] Every chart has data (tested).
- [x] No counters, cell names or node names are published (tested).
- [x] The page opens from a file and fits a 390-pixel screen without sideways scrolling.
- [x] `dashboard/README.md` explains how to open and rebuild it.

## Out of scope

- Live data or a hosted service
- Results for each cell or node

## Notes

Numbers written as part of a sentence, such as "57 cells" in the list of gaps, and the text around the charts are maintained by hand.
