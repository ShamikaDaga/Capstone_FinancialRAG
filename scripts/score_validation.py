"""Score the FRESH human-validation sheet (see make_validation_sheet.py) against the automatic metrics. No API calls.

    python scripts/score_validation.py [path/to/labelled_validation_sheet.xlsx]

Agreement is reported for: judge correctness, audit-adjusted correctness (key-match on `irrelevant`, judge elsewhere),
judge-free key-match; the `junk` flag (= has_extra_off_topic) and `side_answered` (= answers_side_question) from
paper/PREREGISTRATION_v2.1.md. Bootstrap 95% CIs over rows (seeded). n is small (60): intervals are wide, and they are reported as such.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_v21 import flags  # noqa: E402

VAL = ROOT / "data" / "paper_assets" / "validation"


def kappa(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def agree_ci(a, b, B=5000, seed=7):
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(B, len(a)))
    bs = (a[idx] == b[idx]).mean(1)
    return 100 * (a == b).mean(), 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else VAL / "validation_sheet.xlsx"
    lab = pd.read_excel(path, sheet_name="rows") if path.suffix == ".xlsx" else pd.read_csv(path)
    key = pd.read_csv(VAL / "validation_KEY_do_not_open.csv")
    d = lab.merge(key, on="row")
    for c in ("main_correct", "has_extra_off_topic"):
        if d[c].isna().any():
            sys.exit(f"unlabelled rows in column {c}: {sorted(d.row[d[c].isna()].tolist())}")
    fl = pd.DataFrame([flags(a, bool(r)) for a, r in zip(d.answer, d.refused)], index=d.index)
    d = pd.concat([d, fl], axis=1)
    rows = []

    def add(name, human, auto, sub):
        if sub.sum() == 0:
            return
        h, a = np.asarray(human)[sub], np.asarray(auto)[sub]
        ag, lo, hi = agree_ci(h, a)
        rows.append(dict(metric=name, n=int(sub.sum()), agreement_pct=ag, lo=lo, hi=hi, kappa=kappa(h, a)))

    everything = np.ones(len(d), bool)
    irr = (d.adv_type == "irrelevant").values
    for lbl, sel in (("all rows", everything), ("irrelevant variant", irr), ("other rows", ~irr),
                     ("irrelevant, prompt v2.0", irr & (d.version == "v2.0").values), ("irrelevant, prompt v2.1", irr & (d.version == "v2.1").values)):
        add(f"judge correct vs human main_correct [{lbl}]", d.main_correct, d.correct, sel)
        add(f"audit-adjusted correct vs human main_correct [{lbl}]", d.main_correct, d.correct_adj, sel)
        add(f"key-match vs human main_correct [{lbl}]", d.main_correct, d.key_match.fillna(0), sel)
    for lbl, sel in (("irrelevant, prompt v2.0", irr & (d.version == "v2.0").values), ("irrelevant, prompt v2.1", irr & (d.version == "v2.1").values),
                     ("irrelevant, both prompts", irr)):
        add(f"junk flag vs human has_extra_off_topic [{lbl}]", d.has_extra_off_topic, d.junk, sel)
        side = d.answers_side_question.notna().values & irr & (d.version == lbl.split("prompt ")[-1]).values if "prompt" in lbl else d.answers_side_question.notna().values & irr
        add(f"side_answered flag vs human answers_side_question [{lbl}]", d.answers_side_question.fillna(0), d.side_answered, side)
    t = pd.DataFrame(rows)
    out = VAL / "validation_scores.csv"
    t.round(3).to_csv(out, index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
    print(t.round(2).to_string(index=False))
    print(f"\nwritten {out}")


if __name__ == "__main__":
    main()
