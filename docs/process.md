# Development process

## Lifecycle (SDLC)

The project follows an **iterative lifecycle** with two-week iterations. Each iteration has a small, demonstrable goal tied to the roadmap in the README (Demo 2, research paper, final demo).

Each iteration goes through the same steps:

1. **Plan:** pick the specs for the iteration and add them to `docs/iterations.md`.
2. **Specify:** write or update the spec in `docs/specs/` before writing code (see below).
3. **Implement:** small commits on a `feature/<name>` branch.
4. **Test:** unit tests with made-up data in `tests/`. Experiments use the synthetic dataset.
5. **Review:** open a pull request into `dev`, check it against the spec's acceptance criteria, then merge.
6. **Reflect:** record results and anything that changed the plan in `docs/iterations.md`.

A waterfall lifecycle was not used. The behaviour of real network data is not known in advance, so requirements are expected to change once the results come in.

## Spec-driven development (SDD)

Every module or experiment starts from a short spec (`docs/specs/_template.md`). A spec states:

- the goal and why it matters to the research question
- inputs and outputs
- acceptance criteria that a test or experiment can check
- what is out of scope

The code is done when the acceptance criteria pass, not when it "looks finished".

Larger choices that affect the architecture are recorded as **Architecture Decision Records** in `docs/decisions/`. An ADR records the context, the options considered, the decision and its consequences. This keeps the reasoning behind the design traceable for the report.

## Branching

| Branch | Purpose |
| --- | --- |
| `main` | Stable, demo-ready versions only. Updated from `dev` at each milestone. |
| `dev` | Integration branch. Every feature is merged here first. |
| `feature/<name>` | One spec or one piece of work. |
| `docs/<name>` | Documentation-only changes. |
| `fix/<name>` | Bug fixes. |

Branches are merged through pull requests so the history shows each change and why it was made.

## Commits

- Small and focused: one logical change per commit, with the tests passing.
- Commit at least twice a week while working on something, and at least every two weeks overall.
- The message says what changed. The body says why, if it is not obvious.
