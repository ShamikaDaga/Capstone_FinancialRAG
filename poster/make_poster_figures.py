"""Poster charts (simple style), drawn from the same CSVs in data/paper_assets/ as
scripts/make_manuscript_figures.py. Saved at exact printed size so font sizes are true points on A1.

    C:\\Users\\shami\\anaconda3\\python.exe poster\\make_poster_figures.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "data" / "paper_assets"
OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(exist_ok=True)
MM = 1 / 25.4

GREY, TEAL, ORANGE = "#a3a9b1", "#0A7C7F", "#e0662f"
INK, GRID = "#111111", "#e4e4e4"
FS = 18
plt.rcParams.update({
    "font.family": "Arial", "font.size": FS, "axes.edgecolor": "#777777", "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "savefig.dpi": 300, "axes.linewidth": 1.0,
})
NAME = {
    "bm25": "BM25", "dense": "Dense", "hybrid_rerank": "Hybrid + rerank", "hyde": "HyDE", "raptor": "RAPTOR",
    "graphrag": "GraphRAG", "crag": "CRAG", "self_rag": "Self-RAG", "adaptive_rag": "Adaptive-RAG",
    "multi_agent_debate": "Agent debate", "program_of_thought": "Program-of-Thought",
    "hybrid_llmrerank": "Hybrid + LLM re-rank",
}
ELEVEN = ["bm25", "dense", "hybrid_rerank", "hyde", "raptor", "graphrag", "crag", "self_rag", "adaptive_rag",
          "multi_agent_debate", "program_of_thought"]


def core83():
    return pd.read_csv(A / "primary_llmrr" / "summary_core.csv").set_index("arch")


def colour(a):
    return ORANGE if a == "hybrid_llmrerank" else TEAL if a == "hybrid_rerank" else GREY


def clean(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", facecolor="white")
    plt.close(fig)


def accuracy(w, h):
    d = core83().loc[ELEVEN + ["hybrid_llmrerank"]].sort_values("acc")
    fig, ax = plt.subplots(figsize=(w * MM, h * MM), layout="constrained")
    y = np.arange(len(d))
    ax.barh(y, d.acc, color=[colour(a) for a in d.index], height=0.68)
    for yi, (a, r) in zip(y, d.iterrows()):
        ax.text(r.acc + 1.2, yi, f"{r.acc:.1f}%", va="center", fontsize=FS,
                fontweight="bold" if a in ("hybrid_rerank", "hybrid_llmrerank") else "normal")
    ax.set_yticks(y, [NAME[a] for a in d.index])
    for t, a in zip(ax.get_yticklabels(), d.index):
        if a in ("hybrid_rerank", "hybrid_llmrerank"):
            t.set_fontweight("bold")
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID)
    ax.set_xlabel("Questions answered correctly (%)")
    clean(ax)
    save(fig, "img_accuracy")


def recall(w, h):
    d = core83().loc[ELEVEN + ["hybrid_llmrerank"]]
    fig, axes = plt.subplots(1, 2, figsize=(w * MM, h * MM), sharey=True, layout="constrained")
    for ax, c, lab in ((axes[0], "ev_recall", "Right passage found"), (axes[1], "doc_recall", "Right document found")):
        for a, r in d.iterrows():
            ax.scatter(r[c], r.acc, s=170, color=colour(a), edgecolor="white", linewidth=1.2, zorder=3)
        ax.set_xlabel(lab)
        ax.set_xlim(0.3, 1.04)
        ax.set_xticks([0.4, 0.6, 0.8, 1.0], ["0.4", "0.6", "0.8", "1.0"])
        ax.grid(color=GRID)
        clean(ax)
    full = pd.concat([core83(), pd.read_csv(A / "primary_variants" / "summary_core.csv").set_index("arch")
                      .loc[["graphrag_scoped", "raptor_leafpref"]]]).drop(index="closed_book")
    r_ev = np.corrcoef(full.ev_recall, full.acc)[0, 1]      # same 17-system set as report Fig. 4.2
    r_doc = np.corrcoef(full.doc_recall, full.acc)[0, 1]
    m, b = np.polyfit(d.ev_recall, d.acc, 1)
    xs = np.linspace(0.37, 0.98, 2)
    axes[0].plot(xs, m * xs + b, color="#555555", linewidth=1.5, linestyle="--", zorder=2)
    axes[0].set_title(f"Strong link (r = {r_ev:.2f})", loc="left", fontsize=FS + 1, fontweight="bold", color=TEAL)
    axes[1].set_title(f"Weak link (r = {r_doc:.2f})", loc="left", fontsize=FS + 1, fontweight="bold", color="#555555")
    axes[0].set_ylabel("Correct answers (%)")
    save(fig, "img_recall")
    return r_ev, r_doc


def cost(w, h):
    d = core83().loc[ELEVEN + ["hybrid_llmrerank"]]
    fig, ax = plt.subplots(figsize=(w * MM, h * MM), layout="constrained")
    for a, r in d.iterrows():
        ax.scatter(r.cost_per_correct * 100, r.acc, s=170, color=colour(a), edgecolor="white", linewidth=1.2, zorder=3)
    lab = {"hybrid_rerank": (12, 0, "left"), "hybrid_llmrerank": (12, 0, "left"), "crag": (12, 0, "left"),
           "self_rag": (12, 0, "left"), "multi_agent_debate": (0, 18, "center")}
    for a, (dx, dy, ha) in lab.items():
        r = d.loc[a]
        ax.annotate(NAME[a], (r.cost_per_correct * 100, r.acc), xytext=(dx, dy), ha=ha, va="center",
                    textcoords="offset points", fontsize=FS,
                    fontweight="bold" if a in ("hybrid_rerank", "hybrid_llmrerank") else "normal")
    ax.set_xlabel("Cost per correct answer (US cents)")
    ax.set_ylabel("Correct answers (%)")
    ax.set_xlim(0.6, 3.3)
    ax.set_ylim(30, 92)
    ax.grid(color=GRID)
    clean(ax)
    save(fig, "img_cost")


if __name__ == "__main__":
    accuracy(174, 163)
    print("r:", recall(174, 163))
    cost(174, 163)
