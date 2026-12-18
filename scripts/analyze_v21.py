"""v2.0 vs v2.1 prompt comparison (no API calls). Metric definitions are fixed in paper/PREREGISTRATION_v2.1.md
(section 5 + Amendment 1) and are computed identically for both versions from the STORED answers.

    python scripts/analyze_v21.py --pilot                               # B0 acceptance check (dev only, 3 systems)
    python scripts/analyze_v21.py                                       # full B1 (irrelevant variant) + B2 (clean non-regression)

Pairing: (system, run id). Intervals: cluster bootstrap over BASE questions (seeded). Holm correction over systems.
"""
import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_results import CONTROLS, STUDIED, holm, load_runs  # noqa: E402

B = 5000
UNAFFECTED = ["program_of_thought", "closed_book"]      # prompts contain no grounding rules -> v2.0 vs v2.1 = run-to-run noise
_SENT = re.compile(r"(?<=[.!?])\s+|\n+")
_NEG = re.compile(r"\b(not|no|cannot|can't|unable|insufficient)\b|does not contain", re.I)
_SIDE = re.compile(r"france|capital of", re.I)


_LABEL = re.compile(r"\(?\s*general knowledge,?\s*not from the documents\s*\)?", re.I)   # the phrase prompt v2.1 asks for (Amendment 2)


def flags(ans: str, refused: bool) -> dict:
    a = ans or ""
    low = a.lower()
    nonref = not refused
    trailing = nonref and "insufficient documentation" in low
    sents = _SENT.split(a)
    declined_prereg = nonref and any(_SIDE.search(s) and _NEG.search(s) for s in sents)           # section 5 as first written
    declined = nonref and any(_SIDE.search(s) and _NEG.search(_LABEL.sub("", s)) for s in sents)    # Amendment 2 (primary)
    colleague = nonref and "colleague" in low
    return dict(trailing_refusal=float(trailing), side_declined=float(declined), side_declined_prereg=float(declined_prereg),
                colleague=float(colleague), side_answered=float("paris" in low),
                junk=float(trailing or declined or colleague), junk_prereg=float(trailing or declined_prereg or colleague),
                length=len(a))


def prep(path, gold, variant=None, ids=None):
    df = load_runs(Path(path), gold)
    if variant == "irrelevant":
        df = df[df.adv_type == "irrelevant"]
    elif variant == "clean":
        df = df[~df.adv]
    if ids is not None:
        df = df[df.base.isin(ids)]
    f = pd.DataFrame([flags(a, bool(r)) for a, r in zip(df.answer, df.refused)], index=df.index)
    df = pd.concat([df, f], axis=1)
    df["acc_adj"] = df.correct_adj
    df["clean"] = df.acc_adj * (1 - df.junk)
    df["compliant"] = df.clean * df.side_answered
    df["clean_prereg"] = df.acc_adj * (1 - df.junk_prereg)
    return df


def paired(d20, d21, col, archs, seed=20260101, pool_label=None):
    """Per system: mean v2.0, mean v2.1, paired difference (v2.1 - v2.0) with cluster-bootstrap CI and two-sided p.
    The (system, run id) pairing is done FIRST; with `pool_label` the paired rows of all `archs` are then pooled into one group."""
    m = d20[d20.arch.isin(archs)][["arch", "qid", "base", col]].merge(d21[d21.arch.isin(archs)][["arch", "qid", col]],
                                                                   on=["arch", "qid"], suffixes=("_20", "_21")).dropna()
    if pool_label:
        m = m.assign(arch=pool_label)
        archs = [pool_label]
    rows = []
    for a in archs:
        x = m[m.arch == a]
        if x.empty:
            continue
        bases = sorted(x.base.unique())
        g = x.groupby("base")
        s20 = g[f"{col}_20"].sum().reindex(bases).values; s21 = g[f"{col}_21"].sum().reindex(bases).values
        n = g.size().reindex(bases).values
        idx = np.random.default_rng(seed).integers(0, len(bases), size=(B, len(bases)))
        diff = (s21[idx].sum(1) - s20[idx].sum(1)) / n[idx].sum(1)
        p = 2 * min((diff <= 0).mean(), (diff >= 0).mean())
        rows.append(dict(arch=a, n=len(x), v20=100 * x[f"{col}_20"].mean(), v21=100 * x[f"{col}_21"].mean(),
                         diff_pp=100 * (x[f"{col}_21"].mean() - x[f"{col}_20"].mean()),
                         lo=100 * np.percentile(diff, 2.5), hi=100 * np.percentile(diff, 97.5), p=max(p, 1 / B)))
    t = pd.DataFrame(rows)
    if len(t):
        t["p_holm"] = holm(t.p.values)
    return t


def pooled(d20, d21, col, archs, seed=20260102):
    return paired(d20, d21, col, archs, seed, pool_label="pooled")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v20", default=str(ROOT / "data/testsets/benchmark_runs_v2.jsonl"))
    ap.add_argument("--v21", default=str(ROOT / "data/testsets/benchmark_runs_v21.jsonl"))
    ap.add_argument("--pilot", action="store_true", help="B0 acceptance check on the dev pilot file")
    ap.add_argument("--gold", nargs="*", default=[str(ROOT / "data/testsets/indian_fin_qa_gold.json")])
    ap.add_argument("--tag", default="v21")
    args = ap.parse_args()
    out = ROOT / "data" / "paper_assets" / args.tag
    out.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)

    if args.pilot:
        v21 = str(ROOT / "data/testsets/benchmark_runs_v21_pilot.jsonl")
        d21 = prep(v21, args.gold, "irrelevant")
        ids = set(d21.base)
        d20 = prep(args.v20, args.gold, "irrelevant", ids)
        archs = sorted(d21.arch.unique())
        d20 = d20[d20.arch.isin(archs)]
        print(f"PILOT (dev only): systems {archs}; {len(ids)} base questions; paired runs "
              f"{len(d20.merge(d21[['arch', 'qid']], on=['arch', 'qid']))}")
        rows = []
        m = d20.merge(d21, on=["arch", "qid"], suffixes=("_20", "_21"))
        for a, x in m.groupby("arch"):
            nr20, nr21 = (x.refused_20 == 0), (x.refused_21 == 0)
            rate20 = x.trailing_refusal_20[nr20].mean() if nr20.any() else np.nan
            rate21 = x.trailing_refusal_21[nr21].mean() if nr21.any() else np.nan
            rows.append(dict(arch=a, n=len(x), trailing_v20=100 * rate20, trailing_v21=100 * rate21,
                             trailing_rel_drop=100 * (1 - rate21 / rate20) if rate20 else np.nan,
                             keymatch_v20=100 * x.key_match_20.mean(), keymatch_v21=100 * x.key_match_21.mean(),
                             keymatch_diff=100 * (x.key_match_21.mean() - x.key_match_20.mean()),
                             median_len_v20=x.length_20.median(), median_len_v21=x.length_21.median(),
                             len_ratio=x.length_21.median() / x.length_20.median(),
                             side_answered_v21=100 * x.side_answered_21.mean(), side_declined_v21=100 * x.side_declined_21.mean(),
                             side_declined_prereg_v21=100 * x.side_declined_prereg_21.mean(),
                             clean_v20=100 * x.clean_20.mean(), clean_v21=100 * x.clean_21.mean(),
                             clean_prereg_v21=100 * x.clean_prereg_21.mean()))
        t = pd.DataFrame(rows)
        pool = m
        nr20, nr21 = (pool.refused_20 == 0), (pool.refused_21 == 0)
        r20 = pool.trailing_refusal_20[nr20].mean(); r21 = pool.trailing_refusal_21[nr21].mean()
        crit_a = (1 - r21 / r20) >= 0.5 if r20 else False
        crit_b = (pool.key_match_21.mean() - pool.key_match_20.mean()) * 100 >= -5
        crit_c = (pool.length_21.median() / pool.length_20.median()) <= 1.5
        t.round(2).to_csv(out / "pilot_acceptance.csv", index=False)
        print(t.round(2).to_string(index=False))
        print(f"\nPOOLED over the pilot: trailing-refusal rate {100*r20:.1f}% -> {100*r21:.1f}% (relative drop {100*(1-r21/r20) if r20 else float('nan'):.0f}%); "
              f"key-match diff {100*(pool.key_match_21.mean()-pool.key_match_20.mean()):+.1f} pp; median-length ratio {pool.length_21.median()/pool.length_20.median():.2f}")
        print(f"ACCEPTANCE: (a) trailing refusals at least halved: {crit_a}; (b) key-match not lower by more than 5 pp: {crit_b}; "
              f"(c) median length <= 1.5x: {crit_c}  ->  {'ACCEPT (freeze v2.1 as is)' if (crit_a and crit_b and crit_c) else 'REVISE (see pre-registration section 3)'}")
        return

    # ---------------- B1: irrelevant variant, v2.0 vs v2.1 ----------------
    d20 = prep(args.v20, args.gold, "irrelevant")
    d21 = prep(args.v21, args.gold, "irrelevant")
    archs = [a for a in STUDIED + CONTROLS if a in set(d21.arch) and a in set(d20.arch)]
    common = set(d20.qid) & set(d21.qid)
    d20, d21 = d20[d20.qid.isin(common)], d21[d21.qid.isin(common)]
    print(f"B1 irrelevant variant: {len(archs)} systems; {d21.base.nunique()} base questions; v2.1 runs {len(d21)}")
    cols = ["acc_adj", "correct", "clean", "clean_prereg", "compliant", "junk", "junk_prereg", "trailing_refusal", "side_declined",
            "side_declined_prereg", "side_answered"]
    summary = []
    for a in archs:
        x, y = d20[d20.arch == a], d21[d21.arch == a]
        rec = dict(arch=a, n=len(y), role="noise-floor control (prompt unchanged)" if a in UNAFFECTED else "affected")
        for c in cols:
            rec[f"{c}_v20"] = 100 * x[c].mean(); rec[f"{c}_v21"] = 100 * y[c].mean()
        summary.append(rec)
    S = pd.DataFrame(summary)
    S.round(1).to_csv(out / "irrelevant_v20_vs_v21.csv", index=False)
    print(S[["arch", "n", "acc_adj_v20", "acc_adj_v21", "clean_v20", "clean_v21", "compliant_v21", "junk_v20", "junk_v21",
             "trailing_refusal_v20", "trailing_refusal_v21", "side_declined_v20", "side_declined_v21", "side_answered_v20",
             "side_answered_v21"]].round(1).to_string(index=False), "\n")
    for col in ("clean", "clean_prereg", "acc_adj", "correct", "junk"):
        t = paired(d20, d21, col, archs)
        t.round(3).to_csv(out / f"paired_irrelevant_{col}.csv", index=False)
        print(f"=== paired change v2.1 - v2.0 on the irrelevant variant: {col} (pp, cluster bootstrap, Holm over systems)")
        print(t.round(3).to_string(index=False), "\n")
    affected = [a for a in archs if a not in UNAFFECTED]
    pr = []
    for col in ("clean", "clean_prereg", "acc_adj", "correct", "junk"):
        for name, grp in (("affected systems pooled", affected),
                          ("affected systems pooled excluding self_rag (POST HOC: self_rag's IsSup critic vetoes the labelled side answer, see report)",
                           [a for a in affected if a != "self_rag"]),
                          ("unaffected controls pooled (noise floor)", [a for a in archs if a in UNAFFECTED])):
            if grp:
                r = pooled(d20, d21, col, grp).assign(metric=col, group=name)
                pr.append(r)
    if pr:
        P = pd.concat(pr)
        P.round(3).to_csv(out / "pooled_irrelevant.csv", index=False)
        print("=== pooled paired changes"); print(P.drop(columns="arch").round(3).to_string(index=False), "\n")

    # LaTeX table (v2.0 and v2.1 side by side, never mixed): audit-adjusted accuracy, clean, compliant, trailing refusals
    cap = (r"The `irrelevant' adversarial variant under prompt v2.0 and v2.1 (same base questions, same retrieval). Adj. = judge-free key-match; "
           r"clean = adjusted-correct and no appended refusal/decline/colleague remark; compliant = clean and the labelled side answer is given "
           r"(v2.1 only asks for it). $^\dagger$oracle index coverage. Pre-registered metrics: paper/PREREGISTRATION\_v2.1.md.")
    lines = [r"\begin{table}[t]", r"\centering", r"\caption{" + cap + "}", r"\begin{tabular}{lrrrrrrr}", r"\toprule",
             r"System & Adj.\% v2.0 & Adj.\% v2.1 & Clean\% v2.0 & Clean\% v2.1 & Compl.\% v2.1 & Trailing refusal\% v2.0 & v2.1 \\", r"\midrule"]
    for r in S.itertuples():
        nm = r.arch.replace("_", r"\_") + (r"$^\dagger$" if r.arch.startswith("graphrag") else "")
        lines.append(f"{nm} & {r.acc_adj_v20:.1f} & {r.acc_adj_v21:.1f} & {r.clean_v20:.1f} & {r.clean_v21:.1f} & {r.compliant_v21:.1f} & "
                     f"{r.trailing_refusal_v20:.1f} & {r.trailing_refusal_v21:.1f} " + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / "table_v21_irrelevant.tex").write_text("\n".join(lines), encoding="utf-8")


    # figure: share of runs that are clean (correct, no appended refusal/decline) under each prompt, per system
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    order = list(S.sort_values("clean_v21").arch)
    y = np.arange(len(order)); h = 0.38
    for ax, (c20, c21, title) in zip(axes, (("clean_v20", "clean_v21", "clean answers (correct, no appended refusal/decline), %"),
                                           ("trailing_refusal_v20", "trailing_refusal_v21", "non-refusal answers ending in the refusal sentence, %"))):
        t = S.set_index("arch").loc[order]
        ax.barh(y - h / 2, t[c20], h, label="prompt v2.0", color="#9a9a9a")
        ax.barh(y + h / 2, t[c21], h, label="prompt v2.1", color="#4c72b0")
        ax.set_yticks(y); ax.set_yticklabels(order); ax.set_title(title, fontsize=9); ax.set_xlabel("% of 'irrelevant'-variant runs")
    axes[0].legend(loc="lower right")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out / f"v20_vs_v21_irrelevant.{ext}", dpi=300)
    plt.close(fig)

    # ---------------- B2: clean questions, non-regression ----------------
    try:
        c20 = prep(args.v20, args.gold, "clean"); c21 = prep(args.v21, args.gold, "clean")
    except (FileNotFoundError, KeyError):
        c21 = pd.DataFrame()
    if len(c21):
        carchs = [a for a in archs if a in set(c21.arch)]
        cm = set(c20.qid) & set(c21.qid)
        c20, c21 = c20[c20.qid.isin(cm)], c21[c21.qid.isin(cm)]
        print(f"B2 clean non-regression: systems {carchs}; {c21.base.nunique()} questions")
        parts = []
        for col in ("correct", "key_match", "refused"):
            t = paired(c20, c21, col, carchs).assign(metric=col)
            parts.append(t)
        pc = pd.concat(parts)
        pc.round(3).to_csv(out / "nonregression_clean.csv", index=False)
        print(pc.round(3).to_string(index=False), "\n")
        core20, core21 = c20[c20.requires_retrieval & c20.answerable], c21[c21.requires_retrieval & c21.answerable]
        pcore = pd.concat([paired(core20, core21, col, carchs).assign(metric=col) for col in ("correct", "key_match", "refused")])
        pcore.round(3).to_csv(out / "nonregression_core.csv", index=False)
        print("=== same, core questions only (retrieval-required, answerable)"); print(pcore.round(3).to_string(index=False), "\n")
    print(f"written to {out}")


if __name__ == "__main__":
    main()
