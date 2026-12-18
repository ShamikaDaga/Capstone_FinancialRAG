"""Figures for the manuscript (Figs. 2-8), drawn ONLY from the analysis CSVs already in data/paper_assets/.
No API calls, no recomputation of any metric: every plotted value is read from the file named beside it.
Fig. 1 (methodology) is deliberately NOT drawn here: it is built from native shapes in Word (see the drawing guide).

    python scripts/make_manuscript_figures.py      # -> data/paper_assets/manuscript_figures/fig*.png (300 dpi) + .pdf
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "data" / "paper_assets"
OUT = A / "manuscript_figures"
OUT.mkdir(parents=True, exist_ok=True)

# palette: validated categorical slots 1-3 (scripts: dataviz validate_palette, light mode, all pairs) + chart ink
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({
    "font.family": "Arial", "font.size": 7.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 9, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

NAME = {
    "bm25": "BM25", "dense": "Dense", "hybrid_rerank": "Hybrid + rerank", "hyde": "HyDE", "raptor": "RAPTOR",
    "graphrag": "GraphRAG†", "crag": "CRAG", "self_rag": "Self-RAG", "adaptive_rag": "Adaptive-RAG",
    "multi_agent_debate": "Multi-agent debate", "program_of_thought": "Program-of-Thought",
    "closed_book": "Closed-book (control)", "adaptive_rag_noskip": "Adaptive-RAG, no skip (control)",
    "graphrag_scoped": "GraphRAG-scoped† (V)", "raptor_leafpref": "RAPTOR leaf-pref (V)",
    "bm25_k16": "BM25, 16 passages (V)", "hybrid_rerank_k16": "Hybrid + rerank, 16 passages (V)",
    "hybrid_llmrerank": "Hybrid + LLM rerank (V)",
}
CONTROLS = {"closed_book", "adaptive_rag_noskip"}
VARIANTS = {"graphrag_scoped", "raptor_leafpref", "bm25_k16", "hybrid_rerank_k16", "hybrid_llmrerank"}


def group_color(a):
    return ORANGE if a in VARIANTS else AQUA if a in CONTROLS else BLUE


def style(ax, grid_axis="x"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png")
    fig.savefig(OUT / f"{name}.pdf")
    plt.close(fig)


def core83():
    """13 published systems + 3 retrieval variants (primary_llmrr) + 2 fixed variants (primary_variants), original 83 core."""
    t = pd.read_csv(A / "primary_llmrr" / "summary_core.csv")
    v = pd.read_csv(A / "primary_variants" / "summary_core.csv")
    return pd.concat([t, v[v.arch.isin(["graphrag_scoped", "raptor_leafpref"])]], ignore_index=True)


def legend_groups(ax, loc="lower right"):
    for c, lab in ((BLUE, "Studied architecture"), (ORANGE, "Labelled variant (V)"), (AQUA, "Control")):
        ax.scatter([], [], s=28, color=c, label=lab)
    ax.legend(loc=loc, fontsize=7.5, handletextpad=0.3)


# ---- Fig. 2: core accuracy with cluster-bootstrap 95% CI ----------------------------------------------
def fig2():
    d = core83().sort_values("acc")
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    y = np.arange(len(d))
    for yi, (_, r) in zip(y, d.iterrows()):
        c = group_color(r.arch)
        ax.plot([r.acc_lo, r.acc_hi], [yi, yi], color=c, linewidth=1.6, solid_capstyle="round")
        ax.scatter(r.acc, yi, s=34, color=c, zorder=3, edgecolor="white", linewidth=1.2)
        ax.text(r.acc_hi + 1.2, yi, f"{r.acc:.1f}", va="center", fontsize=7, color=INK2)
    ax.set_yticks(y, [NAME[a] for a in d.arch])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Judge accuracy on the 83 core questions (%), 95% cluster-bootstrap CI")
    style(ax)
    legend_groups(ax)
    save(fig, "fig2_core_accuracy_ci")


# ---- Fig. 3: passage-level evidence recall vs accuracy, and document recall for contrast ---------------
def fig3():
    d = core83()
    d = d[d.arch != "closed_book"]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.8), sharey=True)
    for ax, col, lab in ((axes[0], "ev_recall", "Passage-level evidence recall"), (axes[1], "doc_recall", "Document-level recall")):
        for _, r in d.iterrows():
            ax.scatter(r[col], r.acc, s=30, color=group_color(r.arch), edgecolor="white", linewidth=1.0, zorder=3)
        ax.set_xlabel(lab + " (83 core questions)")
        style(ax, "both")
        ax.set_xlim(0.3, 1.02)
    # selective direct labels: the extremes and the systems the text discusses
    for a, (dx, dy, ha) in {"hybrid_llmrerank": (-6, 2, "right"), "hybrid_rerank": (6, -2, "left"), "bm25": (6, -2, "left"),
                            "raptor": (6, -2, "left"), "graphrag": (6, -2, "left")}.items():
        r = d[d.arch == a].iloc[0]
        axes[0].annotate(NAME[a].replace(" (V)", ""), (r.ev_recall, r.acc), xytext=(dx, dy), ha=ha,
                         textcoords="offset points", fontsize=6.8, color=INK2)
    x, yv = d.ev_recall.values, d.acc.values
    r_ev = np.corrcoef(x, yv)[0, 1]
    r_doc = np.corrcoef(d.doc_recall.values, yv)[0, 1]
    axes[0].set_title(f"Pearson r = {r_ev:.2f}", loc="left", fontsize=8, fontweight="normal", color=INK2)
    axes[1].set_title(f"Pearson r = {r_doc:.2f}", loc="left", fontsize=8, fontweight="normal", color=INK2)
    axes[0].set_ylabel("Judge accuracy (%)")
    legend_groups(axes[1], loc="upper left")
    save(fig, "fig3_retrieval_vs_accuracy")
    return r_ev, r_doc


# ---- Fig. 4: accuracy by source type and by question category (two heatmap panels, sequential blue) ------
def fig4():
    order = core83().sort_values("acc", ascending=False).arch.tolist()

    def load(name):
        t = pd.read_csv(A / "primary_llmrr" / name)
        v = pd.read_csv(A / "primary_variants" / name)
        return pd.concat([t, v[v.arch.isin(["graphrag_scoped", "raptor_leafpref"])]], ignore_index=True).set_index("arch").loc[order]

    src, cat = load("acc_by_source_type.csv"), load("acc_by_category.csv")
    panels = [(src, ["annual_report", "review_dataset", "regulator", "brsr"],
               ["Annual\nreport\n(43)", "Review\ndataset\n(23)", "Regulator\n(13)", "BRSR\n(4)"], "(a) By source type"),
              (cat, ["numerical", "factual", "multi_hop", "corporate_review", "regulatory", "brsr"],
               ["Numer-\nical\n(21)", "Factual\n(16)", "Multi-\nhop\n(10)", "Corporate\nreview\n(21)", "Regula-\ntory\n(11)", "BRSR\n(4)"],
               "(b) By question category")]
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("blue", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.4), sharey=True, gridspec_kw={"width_ratios": [4, 6]})
    for ax, (t, cols, hdr, title) in zip(axes, panels):
        m = t[cols].values
        ax.imshow(m, cmap=cmap, vmin=0, vmax=100, aspect="auto")
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                ax.text(j, i, f"{m[i, j]:.0f}", ha="center", va="center", fontsize=6.3, color="white" if m[i, j] >= 62 else INK)
        ax.set_xticks(range(len(cols)), hdr, fontsize=6.5)
        ax.xaxis.tick_top()
        ax.set_title(title, fontsize=7.5, loc="left", pad=26)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xticks(np.arange(-.5, len(cols)), minor=True)
        ax.set_yticks(np.arange(-.5, len(order)), minor=True)
        ax.grid(which="minor", color="white", linewidth=1.5)
        ax.tick_params(which="minor", length=0)
    axes[0].set_yticks(range(len(order)), [NAME[a] for a in order], fontsize=6.8)
    save(fig, "fig4_accuracy_by_source")


# ---- Fig. 5: accuracy against cost per correct answer and unloaded latency (two panels, one axis each) --
def fig5():
    d = core83()
    d = d[d.arch != "closed_book"]
    lat = pd.read_csv(A / "primary" / "latency_unloaded.csv")
    med = lat.groupby("arch").latency_s.median() if "latency_s" in lat.columns else lat.set_index("arch")["median"]
    llm = pd.read_csv(A / "primary" / "latency_unloaded_llmrr.csv")
    med = pd.concat([med, llm.groupby("arch").latency_s.median()])
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.8), sharey=True)
    for _, r in d.iterrows():
        axes[0].scatter(r.cost_per_correct * 100, r.acc, s=30, color=group_color(r.arch), edgecolor="white", linewidth=1, zorder=3)
        if r.arch in med.index:
            axes[1].scatter(med[r.arch], r.acc, s=30, color=group_color(r.arch), edgecolor="white", linewidth=1, zorder=3)
    # per-panel label placement (dx, dy, ha) so each label sits beside its own point
    lab0 = {"bm25": (0, 5, "center"), "hybrid_rerank": (6, -2, "left"), "hybrid_llmrerank": (6, -2, "left"),
            "multi_agent_debate": (-4, 6, "right"), "self_rag": (6, -2, "left"), "crag": (6, -2, "left"), "graphrag": (6, -2, "left")}
    lab1 = {"bm25": (-6, -2, "right"), "hybrid_rerank": (-6, -2, "right"), "hybrid_llmrerank": (-6, -2, "right"),
            "multi_agent_debate": (6, -2, "left"), "self_rag": (6, -6, "left"), "crag": (6, -4, "left"), "graphrag": (6, -2, "left"),
            "raptor": (6, -2, "left")}
    for a, (dx, dy, ha) in lab0.items():
        r = d[d.arch == a].iloc[0]
        axes[0].annotate(NAME[a].replace(" (V)", ""), (r.cost_per_correct * 100, r.acc), xytext=(dx, dy), ha=ha,
                         textcoords="offset points", fontsize=6.8, color=INK2)
    for a, (dx, dy, ha) in lab1.items():
        r = d[d.arch == a].iloc[0]
        axes[1].annotate(NAME[a].replace(" (V)", ""), (med[a], r.acc), xytext=(dx, dy), ha=ha,
                         textcoords="offset points", fontsize=6.8, color=INK2)
    axes[0].set_xlabel("Cost per correct answer (US cents, list price)")
    axes[1].set_xlabel("Median unloaded latency per query (s, log scale)")
    axes[1].set_xscale("log")
    axes[0].set_ylabel("Judge accuracy, 83 core questions (%)")
    for ax in axes:
        style(ax, "both")
    legend_groups(axes[1], loc="lower right")
    save(fig, "fig5_cost_latency_vs_accuracy")
    return med


# ---- Fig. 6: adversarial accuracy, judge vs audit-adjusted, and paired drop ----------------------------
def fig6():
    s = pd.read_csv(A / "primary_llmrr" / "summary_adv.csv")
    sv = pd.read_csv(A / "primary_variants" / "summary_adv.csv")
    s = pd.concat([s, sv[sv.arch.isin(["graphrag_scoped", "raptor_leafpref"])]], ignore_index=True).sort_values("acc_adj")
    rb = pd.read_csv(A / "primary_llmrr" / "robustness_audit_adjusted.csv")
    rv = pd.read_csv(A / "primary_variants" / "robustness_audit_adjusted.csv")
    rb = pd.concat([rb, rv[rv.arch.isin(["graphrag_scoped", "raptor_leafpref"])]], ignore_index=True).set_index("arch").loc[s.arch]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.0), sharey=True, gridspec_kw={"width_ratios": [1.25, 1]})
    y = np.arange(len(s))
    ax = axes[0]
    for yi, (_, r) in zip(y, s.iterrows()):
        ax.plot([r.acc, r.acc_adj], [yi, yi], color=GRID, linewidth=2.2, zorder=1)
    ax.scatter(s.acc, y, s=26, color=ORANGE, label="LLM judge", zorder=3, edgecolor="white", linewidth=1)
    ax.scatter(s.acc_adj, y, s=26, color=BLUE, label="Audit-adjusted", zorder=3, edgecolor="white", linewidth=1)
    ax.set_yticks(y, [NAME[a] for a in s.arch])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Accuracy on 356 adversarial variants (%)")
    ax.legend(loc="lower right", fontsize=7.5)
    style(ax)
    ax = axes[1]
    for yi, a in zip(y, s.arch):
        r = rb.loc[a]
        sig = r.drop_lo > 0
        c = INK if sig else MUTED
        ax.plot([r.drop_lo, r.drop_hi], [yi, yi], color=c, linewidth=1.4)
        ax.scatter(r.drop_pp, yi, s=22, color=c, zorder=3)
    ax.axvline(0, color=AXIS, linewidth=0.8)
    ax.set_xlabel("Paired drop, clean − adversarial (pp), 95% CI")
    style(ax)
    save(fig, "fig6_adversarial")


# ---- Fig. 7: prompt v2.0 vs v2.1 on the irrelevant variant ---------------------------------------------
def fig7():
    t = pd.read_csv(A / "v21" / "irrelevant_v20_vs_v21.csv").sort_values("clean_v21")
    fig, ax = plt.subplots(figsize=(5.6, 3.1))
    y = np.arange(len(t))
    for yi, (_, r) in zip(y, t.iterrows()):
        ax.plot([r.clean_v20, r.clean_v21], [yi, yi], color=GRID, linewidth=2.2, zorder=1)
    ax.scatter(t.clean_v20, y, s=26, color=ORANGE, label="Prompt v2.0", zorder=3, edgecolor="white", linewidth=1)
    ax.scatter(t.clean_v21, y, s=26, color=BLUE, label="Prompt v2.1", zorder=3, edgecolor="white", linewidth=1)
    lab = [NAME[a] + (" *" if r == "noise-floor control (prompt unchanged)" else "") for a, r in zip(t.arch, t.role)]
    ax.set_yticks(y, lab)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Clean answers on the 'irrelevant' variant (%)")
    ax.legend(loc="lower right", fontsize=7.5)
    style(ax)
    save(fig, "fig7_prompt_v20_v21")


# ---- Fig. 8: original core vs held-out extension -------------------------------------------------------
def fig8():
    o = core83().set_index("arch").acc
    e = pd.read_csv(A / "primary_ext_llmrr" / "acc_by_split.csv").set_index("arch").test_ext.dropna()
    keep = [a for a in e.index if a in o.index]
    d = pd.DataFrame({"orig": o[keep], "ext": e[keep]}).sort_values("ext")
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    y = np.arange(len(d))
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.plot([r.orig, r.ext], [yi, yi], color=GRID, linewidth=2.2, zorder=1)
    ax.scatter(d.orig, y, s=26, color=ORANGE, label="Original core (83)", zorder=3, edgecolor="white", linewidth=1)
    ax.scatter(d.ext, y, s=26, color=BLUE, label="Held-out extension (51)", zorder=3, edgecolor="white", linewidth=1)
    ax.set_yticks(y, [NAME[a] for a in d.index])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Judge accuracy, retrieval-required answerable questions (%)")
    ax.legend(loc="lower right", fontsize=7.5)
    style(ax)
    save(fig, "fig8_original_vs_extension")


if __name__ == "__main__":
    fig2()
    r = fig3()
    fig4()
    med = fig5()
    fig6()
    fig7()
    fig8()
    stats = ("Pearson r across the 17 retrieving systems of Fig. 3 (83 core questions; closed_book excluded):\n"
             f"  passage-level evidence recall vs judge accuracy = {r[0]:.3f}\n  document-level recall vs judge accuracy = {r[1]:.3f}\n"
             "Median unloaded latency (s), primary/latency_unloaded.csv + latency_unloaded_llmrr.csv:\n" + med.round(2).to_string() + "\n")
    (OUT / "fig_stats.txt").write_text(stats, encoding="utf-8")
    print(stats)
    print("written", OUT)
