"""Why do some systems fail on the company-review datasets? (local, no API)

For each review-dataset question: was the gold row in the retrieved text (evidence recall), and did the
system answer correctly -- split by which dataset file the question targets and by system."""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from app.evaluation.metrics_engine import evidence_recall, is_refusal  # noqa: E402

gold = {q["id"]: q for q in json.loads((ROOT / "data/testsets/indian_fin_qa_gold.json").read_text(encoding="utf-8"))}
short = {"4_Corporate_Reviews/2_AmbitionBox/output.csv": "output.csv",
         "4_Corporate_Reviews/1_Top_Indian_Companies_Dataset/ambitionbox_companies.xlsx": "companies.xlsx",
         "4_Corporate_Reviews/3_Indian_Startup_Layoff/Layoffs_Dataset.csv": "layoffs.csv"}
latest = {}
for l in open(ROOT / "data/testsets/benchmark_runs_v2.jsonl", encoding="utf-8"):
    l = l.strip()
    if l:
        r = json.loads(l); latest[(r["arch"], r["qid"])] = r
rows = []
for (arch, qid), r in latest.items():
    if "_adv_" in qid or not r["metrics"]:
        continue
    g = gold[qid]
    if g["source_type"] != "review_dataset" or len(g["relevant_sources"]) != 1 or not g["evidence"]:
        continue
    texts = [x["text"] for x in r["retrieved"]]
    rows.append(dict(arch=arch, dataset=short[g["relevant_sources"][0]], qid=qid,
                     ev=evidence_recall(texts, g["evidence"]), correct=float(r["metrics"]["correct"]),
                     refused=float(is_refusal(r["answer"] or ""))))
d = pd.DataFrame(rows)
print("Single-dataset review questions (clean). n questions per file:", d.groupby("dataset").qid.nunique().to_dict(), "\n")
for col, title in (("ev", "evidence recall (gold row present in retrieved text)"), ("correct", "judge accuracy"), ("refused", "refusal rate")):
    t = d.pivot_table(index="arch", columns="dataset", values=col, aggfunc="mean")
    print(f"=== {title}")
    print((t * (100 if col != "ev" else 1)).round(2 if col == "ev" else 0).to_string(), "\n")
