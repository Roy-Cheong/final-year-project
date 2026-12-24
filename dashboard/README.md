# Status dashboard

One page for meetings: what the project does, what has been tested, what is lacking and what to improve next. The spec is [Spec 005](../docs/specs/005-status-dashboard.md).

## Open it

Download or clone the repository and open `dashboard/index.html` in a browser. It needs no server, internet connection or installation.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The page: text, layout and charts |
| `data.js` | Every number the page shows. Generated, so do not edit it by hand |
| `build.py` | Writes `data.js` from the experiment results and the dataset |
| `standalone.js` | Colours and a small helper, so the page runs on its own |

## Update the numbers

The dataset has to be in place first (see [`data/README.md`](../data/README.md)). From the repository root:

```bash
python experiments/exp003/run.py
python dashboard/build.py
pytest tests/test_dashboard.py
```

The text around the numbers is written by hand. After a rebuild, read the page and check that each sentence still matches its number. Update the status date near the top too.

## Where the numbers come from

| Part of the page | Source |
| --- | --- |
| Sample sizes, Experiment 3 | `outputs/exp003/grid.parquet` |
| Experiments 1 and 2 | Copied from the write-ups in [`docs/experiments/`](../docs/experiments/) into `build.py` |
| Interval coverage, two-stage margins, pilot planning, time of day | **Early checks** calculated in `build.py`. They are exploratory and not yet a written-up experiment |

Only summaries are published. No counters, cell names or node names are written to `data.js`, and a test checks this.
