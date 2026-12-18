"""Publication-ready LaTeX table + 300 DPI Pareto/latency figures.

Usage (from repo root or anywhere): python scripts/generate_paper_assets.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import matplotlib.pyplot as plt
import seaborn as sns

from app.core import config
from app.evaluation.evaluator import summarize

METRICS = [
    ("recall_at_k", "Recall@K", False),
    ("precision_at_k", "Precision@K", False),
    ("mrr", "MRR", False),
    ("answer_accuracy_pct", "Ans.\\ Acc.\\%", False),
    ("numerical_accuracy_pct", "Num.\\ Acc.\\%", False),
    ("execution_accuracy_pct", "Exec.\\ Acc.\\%", False),
    ("faithfulness_pct", "Faithfulness\\%", False),
    ("answer_relevance_pct", "Relevance\\%", False),
    ("hallucination_rate_pct", "Halluc.\\%", True),   # lower is better
    ("avg_latency_s", "Latency (s)", True),
    ("avg_total_tokens", "Tokens", True),
    ("cost_per_correct_usd", "\\$/Correct", True),
    ("adversarial_accuracy_pct", "Adv.\\ Acc.\\%", False),
]


def _rank_cells(values: list[float | None], lower_is_better: bool):
    present = [(i, v) for i, v in enumerate(values) if v is not None]
    ordered = sorted(present, key=lambda iv: iv[1], reverse=not lower_is_better)
    best = ordered[0][0] if ordered else None
    second = ordered[1][0] if len(ordered) > 1 else None
    return best, second


def build_latex_table(summary: dict) -> str:
    archs = list(summary)
    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Benchmark comparison of 11 RAG/Agentic architectures on the Indian financial QA set.}",
        "\\label{tab:benchmark_results}",
        "\\resizebox{\\textwidth}{!}{%",
        "\\begin{tabular}{l" + "c" * len(METRICS) + "}",
        "\\toprule",
        "Architecture & " + " & ".join(label for _, label, _ in METRICS) + " \\\\",
        "\\midrule",
    ]
    columns = {key: [summary[a].get(key) for a in archs] for key, _, _ in METRICS}
    ranks = {key: _rank_cells(columns[key], lower) for key, _, lower in METRICS}

    for i, arch in enumerate(archs):
        cells = [arch.replace("_", "\\_")]
        for key, _, _ in METRICS:
            v = columns[key][i]
            cell = "--" if v is None else f"{v:.2f}"
            best, second = ranks[key]
            if i == best:
                cell = f"\\textbf{{{cell}}}"
            elif i == second:
                cell = f"\\underline{{{cell}}}"
            cells.append(cell)
        lines.append(" & ".join(cells) + " \\\\")

    lines += ["\\bottomrule", "\\end{tabular}%", "}", "\\end{table}"]
    return "\n".join(lines)


def build_figures(summary: dict):
    sns.set_theme(style="whitegrid")
    archs = list(summary)
    pairs = [
        ("cost_per_correct_usd", "answer_accuracy_pct", "Cost per Correct Answer (USD)", "Answer Accuracy (%)", "pareto_cost_vs_accuracy"),
        ("avg_latency_s", "faithfulness_pct", "End-to-End Latency (s)", "Faithfulness (%)", "pareto_latency_vs_faithfulness"),
        ("avg_total_tokens", "adversarial_accuracy_pct", "Total Tokens", "Adversarial Accuracy (%)", "pareto_tokens_vs_robustness"),
    ]
    for xk, yk, xl, yl, fname in pairs:
        xs = [summary[a].get(xk) for a in archs]
        ys = [summary[a].get(yk) for a in archs]
        if all(v is None for v in xs) or all(v is None for v in ys):
            continue
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.scatter(xs, ys, s=80)
        for x, y, label in zip(xs, ys, archs):
            if x is not None and y is not None:
                ax.annotate(label, (x, y), fontsize=8, xytext=(4, 4), textcoords="offset points")
        ax.set_xlabel(xl)
        ax.set_ylabel(yl)
        ax.set_title(f"{yl} vs. {xl}")
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(config.ASSETS_DIR / f"{fname}.{ext}", dpi=300)
        plt.close(fig)


def main():
    summary = summarize()
    if not summary:
        print("No benchmark results found — run scripts/run_benchmark.py first.")
        return
    latex = build_latex_table(summary)
    (config.ASSETS_DIR / "benchmark_results.tex").write_text(latex, encoding="utf-8")
    build_figures(summary)
    print(f"Wrote LaTeX table + figures to {config.ASSETS_DIR}")


if __name__ == "__main__":
    main()
