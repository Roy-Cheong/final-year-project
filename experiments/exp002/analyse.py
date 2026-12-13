"""Summarise Experiment 002 (run run.py first).

    python experiments/exp002/analyse.py

The main comparison is Neyman-allocated stratified sampling at n = 12 cells.
Availability is left out of rankings: every cell has the same value, so
there is no sampling error to reduce.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/exp002"
KPIS = ["rrc", "bearer", "ho", "prb", "thp"]
REAL = ["CM", "CM_noise", "history", "history_volatility", "history_trend", "history_outliers",
        "clustering", "learned_tree", "hybrid"]
DESIGN, N = "strat_neyman", 12
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_colwidth", 60)


def title(t: str) -> None:
    print(f"\n{'=' * 100}\n{t}\n{'=' * 100}")


def spearman(a: pd.Series, b: pd.Series) -> float:
    ok = a.notna() & b.notna()
    return float(np.corrcoef(a[ok].rank(), b[ok].rank())[0, 1]) if ok.sum() > 3 else np.nan


def main() -> None:
    res = pd.read_parquet(OUT / "results.parquet")
    res = res[res.kpi.isin(KPIS)]
    counts = json.load(open(OUT / "categorisation_counts.json"))
    kinds = res.drop_duplicates("split").set_index("split").kind

    title("A. Categorisations per split (unique partitions)")
    c = pd.DataFrame({s: v["by_family"] for s, v in counts.items()}).T.fillna(0).astype(int)
    c["non_random"] = c.drop(columns=["random", "oracle"], errors="ignore").sum(1)
    print(c.describe().loc[["min", "50%", "max"]].round(0).astype(int).to_string())
    print(f"total scored rows: {len(res):,}")

    title("B. Non-stratified designs: median RE by split kind (n = 12)")
    b = res[(res.family == "baseline") & (res.n == N)]
    print(b.pivot_table(index=["design", "kpi"], columns="kind", values="RE", aggfunc="median").round(2).to_string())

    main_ = res[(res.design == DESIGN) & (res.n == N)]
    rand = main_[main_.family == "random"]
    null95 = rand.groupby(["split", "kpi"]).RE.quantile(0.95).rename("null95")
    null_max = rand.groupby(["split", "kpi"]).RE.max().rename("null_max")
    real = main_[main_.family.isin(REAL)].join(null95, on=["split", "kpi"])
    real["beats"] = real.RE > real.null95

    title("C. Share of each family that beats the best 5% of random groupings, by split kind")
    share = real.groupby(["family", "kind"]).beats.mean().unstack() * 100
    print(share.round(1).to_string())
    print("\nluck ceiling - best random grouping's RE (median over splits):")
    print(null_max.groupby("kpi").median().round(2).to_string())

    title("D. Best categorisation per family (median over splits of each family's best RE)")
    best = real.groupby(["family", "split", "kpi"]).RE.max().groupby(["family", "kpi"]).median().unstack()
    print(best[KPIS].round(2).to_string())

    title("E. Does a categorisation that works on one split work on others? (Spearman rank correlation of RE)")
    for kpi in ("rrc", "prb", "thp"):
        piv = real[real.kpi == kpi].pivot_table(index="cat", columns="split", values="RE")
        piv = piv.dropna(thresh=int(0.8 * piv.shape[1]))
        corr = pd.DataFrame({a: {b_: spearman(piv[a], piv[b_]) for b_ in piv} for a in piv})
        k = kinds.reindex(corr.index)
        tbl = corr.groupby(k.values).mean().T.groupby(k.values).mean()
        print(f"\n{kpi}: mean pairwise correlation between split kinds ({len(piv)} categorisations)")
        print(tbl.round(2).to_string())

    title("F. Winner's curse: pick the best on the selection split (days 1-7 -> 8-15), use it on forward (1-15 -> 16-30)")
    rows = []
    for kpi in KPIS:
        sel = real[(real.split == "selection_w1_to_w2") & (real.kpi == kpi)].sort_values("RE", ascending=False)
        fwd = real[(real.split == "forward_halves") & (real.kpi == kpi)].set_index("cat")
        for top in (1, 10, 50):
            names = sel.cat.head(top)
            on_fwd = fwd.RE.reindex(names)
            rows.append(dict(kpi=kpi, picked=f"top {top}", RE_when_picked=sel.RE.head(top).mean(),
                             RE_on_forward=on_fwd.mean(), forward_best=fwd.RE.max(),
                             forward_random95=null95.loc[("forward_halves", kpi)],
                             still_beat_random=f"{(on_fwd > null95.loc[('forward_halves', kpi)]).mean() * 100:.0f}%",
                             example=names.iloc[0]))
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    title("F2. Same test for every pair of fixed splits: RE on the new split / RE when picked (top 10)")
    fixed = [s for s in kinds.index if kinds[s] != "random"]
    shrink = []
    for kpi in KPIS:
        sub = real[real.kpi == kpi].pivot_table(index="cat", columns="split", values="RE")
        for a in fixed:
            top = sub[a].nlargest(10).index
            for b_ in fixed:
                if a != b_:
                    shrink.append(dict(kpi=kpi, pick_kind=kinds[a], use_kind=kinds[b_],
                                       kept=float(sub.loc[top, b_].mean() / sub.loc[top, a].mean())))
    sh = pd.DataFrame(shrink)
    print(sh.pivot_table(index="pick_kind", columns="use_kind", values="kept", aggfunc="median").round(2).to_string())

    title("G. Most robust categorisations across all 34 splits (n = 12, Neyman)")
    for kpi in KPIS:
        g = real[real.kpi == kpi].groupby(["cat", "family"]).agg(
            splits=("RE", "size"), beats_random=("beats", "mean"), median_RE=("RE", "median"), worst_RE=("RE", "min"))
        g = g[g.splits >= 30].sort_values(["beats_random", "median_RE"], ascending=False).head(8)
        g["beats_random"] = (g.beats_random * 100).round(0).astype(int).astype(str) + "%"
        print(f"\n{kpi}:")
        print(g.round(2).to_string())

    title("H. Adding the history adjustment on top (median RE of each family's best, by split kind)")
    adj = res[(res.design.isin([DESIGN, DESIGN + "+hist_adj"])) & (res.n == N) & res.family.isin(REAL + ["oracle"])]
    t = adj.groupby(["design", "family", "split", "kpi"]).RE.max().reset_index()
    t["kind"] = t.split.map(kinds)
    print(t.pivot_table(index=["design", "kpi"], columns="kind", values="RE", aggfunc="median").round(2).to_string())

    title("I. CM noise parameters (meaningless by construction) vs random groupings")
    noise = real[real.family == "CM_noise"]
    print(f"share beating random 95th percentile: {noise.beats.mean() * 100:.1f}% (5% expected by luck)")
    print(noise.groupby("kpi").RE.agg(["median", "max"]).round(2).to_string())


if __name__ == "__main__":
    main()
