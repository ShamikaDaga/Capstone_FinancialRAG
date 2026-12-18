"""Score the human audit of the LLM judge.

1. `python scripts/analyze_results.py` writes data/paper_assets/<tag>/human_audit_sheet.csv
   (150 answers, stratified by judge verdict x source type, judge verdict shown in `judge_correct`).
2. Open it, fill the `human_correct` column with 1 (the answer states the gold facts) or 0.
   Judge the ANSWER against the GOLD ANSWER only, ignoring the judge's verdict.
3. `python scripts/score_audit.py data/paper_assets/primary/human_audit_sheet.csv`

Reports raw agreement, Cohen's kappa, and per-verdict precision, with bootstrap 95% CIs.
"""
import sys

import numpy as np
import pandas as pd


def kappa(a, b):
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def main(path):
    d = pd.read_csv(path)
    d = d[d.human_correct.astype(str).isin(["0", "1", "0.0", "1.0"])].copy()
    d["human_correct"] = d.human_correct.astype(float)
    if d.empty:
        print("no labelled rows (fill human_correct with 0/1)")
        return
    h, j = d.human_correct.values, d.judge_correct.values
    rng = np.random.default_rng(0)
    idx = [rng.integers(0, len(d), len(d)) for _ in range(3000)]
    agree = np.array([(h[i] == j[i]).mean() for i in idx]); kap = np.array([kappa(h[i], j[i]) for i in idx])
    print(f"n={len(d)}  agreement={100 * (h == j).mean():.1f}% [{100 * np.percentile(agree, 2.5):.1f}, {100 * np.percentile(agree, 97.5):.1f}]"
          f"  kappa={kappa(h, j):.3f} [{np.nanpercentile(kap, 2.5):.3f}, {np.nanpercentile(kap, 97.5):.3f}]")
    print(f"judge said correct -> human agrees {100 * h[j == 1].mean():.1f}% (n={int((j == 1).sum())})")
    print(f"judge said incorrect -> human says incorrect {100 * (1 - h[j == 0].mean()):.1f}% (n={int((j == 0).sum())})")


if __name__ == "__main__":
    main(sys.argv[1])
