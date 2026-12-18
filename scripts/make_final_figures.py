"""Extra publication figures built from the analysis CSVs (no API, no recomputation of results):
  1. taxonomy.{png,pdf}            how each system's core runs ended (primary run)
  2. latency_vs_accuracy.{png,pdf} unloaded median latency vs core accuracy (task D)
  3. variants_before_after.{png,pdf}  graphrag / raptor vs their labelled fixed variants, by source type (core)
  4. original_vs_extension.{png,pdf}  core accuracy on the original 83 questions vs the held-out extension (51)
  5. judge_vs_adjusted.{png,pdf}   judge accuracy vs audit-adjusted accuracy on the adversarial variants

    python scripts/make_final_figures.py     # -> data/paper_assets/final_figures/
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "data" / "paper_assets"
OUT = A / "final_figures"
OUT.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid", context="paper")


def save(fig, name):
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=300)
    plt.close(fig)


def lab(a):
    return a + ("†" if a.startswith("graphrag") else "")


def main():
    core = pd.read_csv(A / "primary" / "summary_core.csv")
    # 1 taxonomy
    t = pd.read_csv(A / "primary" / "taxonomy.csv").set_index("arch")
    t["other"] = (100 - t[["correct", "retrieval_miss", "refused_with_evidence", "wrong_with_evidence"]].sum(axis=1)).clip(lower=0)
    order = list(t.sort_values("correct").index)
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    left = np.zeros(len(order))
    for col, color, name in (("correct", "#4c9a6a", "correct"), ("wrong_with_evidence", "#d9a441", "wrong although evidence retrieved"),
                             ("refused_with_evidence", "#9a7bb5", "refused although evidence retrieved"),
                             ("retrieval_miss", "#c75c5c", "evidence not retrieved (and not correct)"), ("other", "#bbbbbb", "other")):
        v = t.loc[order, col].values
        ax.barh([lab(a) for a in order], v, left=left, color=color, label=name)
        left += v
    ax.set_xlabel("% of core questions"); ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.45, -0.12), ncol=2, frameon=False)
    save(fig, "taxonomy")

    # 2 latency vs accuracy
    lp = A / "primary" / "latency_unloaded.csv"
    if lp.exists():
        lat = pd.read_csv(lp).groupby("arch").latency_s.agg(median="median", p90=lambda x: x.quantile(0.9)).reset_index()
        d = core.merge(lat, on="arch")
        fig, ax = plt.subplots(figsize=(6.4, 4.6))
        for r in d.itertuples():
            ax.errorbar(r.median, r.acc, yerr=[[r.acc - r.acc_lo], [r.acc_hi - r.acc]], fmt="o", capsize=2, ms=5)
            ax.annotate(lab(r.arch), (r.median, r.acc), fontsize=7, xytext=(4, 3), textcoords="offset points")
        ax.set_xscale("log"); ax.set_xlabel("median unloaded latency per query (s, sequential run; log scale)"); ax.set_ylabel("core accuracy (%) [95% CI]")
        save(fig, "latency_vs_accuracy")

    # 3 variants before/after by source type
    vp = A / "primary_variants" / "acc_by_source_type.csv"
    if vp.exists():
        v = pd.read_csv(vp).set_index("arch")
        pairs = [("graphrag", "graphrag_scoped"), ("raptor", "raptor_leafpref")]
        cols = [c for c in v.columns]
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
        for ax, (o, n) in zip(axes, pairs):
            x = np.arange(len(cols)); w = 0.38
            ax.bar(x - w / 2, v.loc[o, cols].values, w, label=lab(o) + " (original)", color="#9a9a9a")
            ax.bar(x + w / 2, v.loc[n, cols].values, w, label=lab(n) + " (fixed variant)", color="#4c72b0")
            ax.set_xticks(x); ax.set_xticklabels([c.replace("_", "\n") for c in cols], fontsize=8); ax.legend(fontsize=7)
        axes[0].set_ylabel("core accuracy (%)")
        save(fig, "variants_before_after")

    # 4 original vs extension
    sp = A / "primary_ext" / "acc_by_split.csv"
    if sp.exists():
        s = pd.read_csv(sp).set_index("arch")
        s["orig"] = (s["dev"] * 29 + s["test"] * 54) / 83
        order = list(s.drop(index=[a for a in ("closed_book",) if a in s.index]).sort_values("orig").index)
        fig, ax = plt.subplots(figsize=(6.4, 4.8))
        y = np.arange(len(order))
        ax.hlines(y, s.loc[order, "test_ext"], s.loc[order, "orig"], color="#bbbbbb")
        ax.scatter(s.loc[order, "orig"], y, label="original 83 core questions", color="#4c72b0", zorder=3)
        ax.scatter(s.loc[order, "test_ext"], y, label="held-out extension (51)", color="#c75c5c", zorder=3)
        ax.set_yticks(y); ax.set_yticklabels([lab(a) for a in order]); ax.set_xlabel("judge accuracy on core questions (%)"); ax.legend(fontsize=8)
        save(fig, "original_vs_extension")

    # 5 judge vs adjusted on adversarial variants
    ap = A / "primary" / "summary_adv.csv"
    if ap.exists():
        a = pd.read_csv(ap).set_index("arch")
        order = list(a.sort_values("acc_adj").index)
        fig, ax = plt.subplots(figsize=(6.6, 4.8))
        y = np.arange(len(order)); h = 0.28
        ax.barh(y - h, a.loc[order, "acc"], h, label="LLM judge", color="#9a9a9a")
        ax.barh(y, a.loc[order, "acc_adj"], h, label="audit-adjusted (key-match on 'irrelevant')", color="#4c72b0")
        ax.barh(y + h, a.loc[order, "acc_strict"], h, label="strict (+ no extra off-topic text), prompt v2.0", color="#c75c5c")
        ax.set_yticks(y); ax.set_yticklabels([lab(x) for x in order]); ax.set_xlabel("accuracy on the 356 adversarial variants (%)"); ax.legend(fontsize=7)
        save(fig, "judge_vs_adjusted_adversarial")
    print("figures in", OUT)


if __name__ == "__main__":
    main()
