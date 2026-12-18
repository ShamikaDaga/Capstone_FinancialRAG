"""Human-audit analysis (local, no API). Compares the human labels with (a) the LLM judge,
(b) the judge-free key-match, and reports where each disagrees.

    python scripts/audit_analysis.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from app.evaluation.metrics_engine import is_refusal, key_match, key_recall  # noqa: E402

gold = {q["id"]: q for q in json.loads((ROOT / "data/testsets/indian_fin_qa_gold.json").read_text(encoding="utf-8"))}
sheet = pd.read_excel(ROOT / "data/paper_assets/primary/human_audit_sheet.xlsx")
sheet["xl"] = np.arange(len(sheet)) + 2
# labels: "resolved" (default) = the annotator's own clarification applied (scripts/resolve_audit_labels.py);
#         "written" = exactly as typed in the sheet (rows 73/88/89 blank)
LABELS = sys.argv[1] if len(sys.argv) > 1 else "resolved"
if LABELS == "resolved":
    res = pd.read_csv(ROOT / "data/paper_assets/primary/human_audit_resolved.csv", encoding="utf-8-sig")
    sheet["human_correct"] = res.human_content_correct.values
print(f"[labels: {LABELS}]")
runs = {}
for l in open(ROOT / "data/testsets/benchmark_runs_v2.jsonl", encoding="utf-8"):
    l = l.strip()
    if l:
        r = json.loads(l); runs[(r["arch"], r["qid"])] = r


def feats(row):
    g = gold[row.qid.split("_adv_")[0]]
    m = runs[(row.arch, row.qid)]["metrics"]
    keys = g.get("answer_keys") or g.get("evidence")
    ans = str(row.answer)
    if not g["answerable"]:
        km = is_refusal(ans)
    else:
        km = key_match(ans, keys) if keys else None
    return pd.Series({
        "variant": row.qid.split("_adv_")[1] if "_adv_" in row.qid else "clean",
        "key_match": None if km is None else float(km),
        "key_recall": key_recall(ans, keys) if (keys and g["answerable"]) else None,
        "refused_flag": float(m["refused"]),
        "answerable": g["answerable"],
    })


sheet = pd.concat([sheet, sheet.apply(feats, axis=1)], axis=1)
lab = sheet[sheet.human_correct.notna()].copy()
lab["H"] = lab.human_correct.astype(float)
print(f"rows {len(sheet)} | human-labelled {len(lab)} | blank rows (xl): {sheet[sheet.human_correct.isna()].xl.tolist()}\n")


def kappa(a, b):
    po = (a == b).mean(); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def boot(a, b, fn, n=4000, seed=0):
    rng = np.random.default_rng(seed); v = [fn(a[i], b[i]) for i in (rng.integers(0, len(a), len(a)) for _ in range(n))]
    return np.nanpercentile(v, [2.5, 97.5])


def report(name, pred, sub=None):
    d = lab if sub is None else sub
    d = d[pred(d).notna()]
    h, p = d.H.values, pred(d).astype(float).values
    ag = (h == p).mean(); lo, hi = boot(h, p, lambda x, y: (x == y).mean())
    k = kappa(h, p); klo, khi = boot(h, p, kappa)
    fp = int(((p == 1) & (h == 0)).sum()); fn = int(((p == 0) & (h == 1)).sum())
    print(f"{name:42s} n={len(d):3d} agree={100*ag:5.1f}% [{100*lo:4.1f},{100*hi:4.1f}] kappa={k:.3f} [{klo:.2f},{khi:.2f}]  "
          f"metric-says-correct-but-human-no={fp:2d}  metric-says-wrong-but-human-yes={fn:2d}")


lab["adj"] = np.where((lab.variant == "irrelevant") & lab.key_match.notna(), lab.key_match, lab.judge_correct)
lab["adj"] = lab["adj"].astype(float)
print(f"=== agreement with the human labels [{LABELS}]")
report("LLM judge", lambda d: d.judge_correct)
report("judge-free key-match (fixed keys)", lambda d: d.key_match)
report("AUDIT-ADJUSTED (key-match on 'irrelevant')", lambda d: d.adj)
report("LLM judge (irrelevant variants only)", lambda d: d.judge_correct, lab[lab.variant == "irrelevant"])
report("key-match (irrelevant variants only)", lambda d: d.key_match, lab[lab.variant == "irrelevant"])
report("LLM judge (all other rows)", lambda d: d.judge_correct, lab[lab.variant != "irrelevant"])
report("key-match (all other rows)", lambda d: d.key_match, lab[lab.variant != "irrelevant"])

# rows where the user's own note says the main answer is correct but the label is 0
contradict = [111, 112, 117, 120, 127]
alt = lab.copy()
alt.loc[alt.xl.isin(contradict), "H"] = 1.0
print("\n=== SENSITIVITY: if rows", contradict, "(note says correct, label says 0) were meant to be 1")
lab_backup = lab; lab = alt
report("LLM judge", lambda d: d.judge_correct)
report("judge-free key-match (fixed keys)", lambda d: d.key_match)
report("AUDIT-ADJUSTED (key-match on 'irrelevant')", lambda d: d.adj)
lab = lab_backup

print("\n=== where judge-free key-match disagrees with the human (labels as written)")
for _, r in lab[(lab.key_match.notna()) & (lab.key_match != lab.H)].iterrows():
    print(f"xl{r.xl:3d} {r.qid:26s} {r.arch:19s} human={int(r.H)} key_match={int(r.key_match)} key_recall={r.key_recall} judge={int(r.judge_correct)} :: {str(r.answer)[:90]!r}")

print("\n=== partial-credit rows (key_recall strictly between 0 and 1)")
for _, r in sheet[(sheet.key_recall > 0) & (sheet.key_recall < 1)].iterrows():
    h = "blank" if pd.isna(r.human_correct) else int(r.human_correct)
    print(f"xl{r.xl:3d} {r.qid:26s} {r.arch:19s} key_recall={r.key_recall:.2f} human={h} judge={int(r.judge_correct)}")

print("\n=== composition")
print(lab.groupby("variant").agg(n=("H", "size"), human_correct=("H", "mean"), judge_correct=("judge_correct", "mean")).round(2).to_string())
