"""Zero-cost audit of the superseded v1 run (no API calls).

Re-scores the archived v1 answers (2,200 runs: 11 systems x 40 dev questions x clean+4 adversarial)
with the v2 judge-free metrics, and quantifies the confounds the v2 protocol removes:

  1. refusal rate per system (v1 used a different abstention prompt in one system)
  2. judge-free key-match accuracy vs v1's judge-based accuracy on the same answers
  3. Adaptive-RAG decomposed by route against dense on the very same questions
  4. how much of each system's accuracy is on questions that need no retrieval

    python scripts/rescore_v1_free.py
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.evaluation.metrics_engine import is_refusal, key_match  # noqa: E402

V1 = ROOT / "data/testsets/_archive/v1_final_2200runs"
gold = {q["id"]: q for q in json.loads((ROOT / "data/testsets/indian_fin_qa_gold.json").read_text(encoding="utf-8"))}
res = json.loads((V1 / "benchmark_results.json").read_text(encoding="utf-8"))

def base(qid): return qid.split("_adv_")[0]

# numeric v1 questions have no answer_keys: grade them with the same numeric tolerance rule
from app.evaluation.metrics_engine import numerical_match  # noqa: E402

def free_correct(qid, answer):
    g = gold[base(qid)]
    if not g["answerable"]:
        return is_refusal(answer)
    keys = g.get("answer_keys") or g.get("evidence")
    if keys:
        return bool(key_match(answer or "", keys))
    if g.get("is_numerical") and g.get("expected_value") is not None:
        return numerical_match(g["expected_value"], answer or "", g.get("tolerance_pct") or 0.5)
    return None

rows = collections.defaultdict(lambda: collections.defaultdict(list))
for arch, by_q in res.items():
    for qid, r in by_q.items():
        if not r.get("metrics"):
            continue
        a = r["answer"] or ""
        g = gold[base(qid)]
        clean = "_adv_" not in qid
        fc = free_correct(qid, a)
        rows[arch]["refused"].append(is_refusal(a))
        if clean:
            rows[arch]["v1_judge_clean"].append(bool(r["metrics"]["correct"]))
            if fc is not None:
                rows[arch]["free_clean"].append(fc)
                if g["requires_retrieval"] and g["answerable"]:
                    rows[arch]["free_core"].append(fc)
                elif not g["requires_retrieval"] and g["answerable"]:
                    rows[arch]["free_noretr"].append(fc)

pct = lambda v: 100 * sum(v) / len(v) if v else float("nan")
print("v1 archive re-scored WITHOUT any LLM (judge-free key-match / numeric tolerance), 40 dev questions\n")
print(f"{'system':22s} {'refusal%':>9s} {'v1 judge acc':>13s} {'free acc':>9s} {'free: retrieval-req':>20s} {'free: no-retrieval':>19s}")
for arch in res:
    r = rows[arch]
    print(f"{arch:22s} {pct(r['refused']):9.1f} {pct(r['v1_judge_clean']):13.1f} {pct(r['free_clean']):9.1f} "
          f"{pct(r['free_core']):14.1f} (n={len(r['free_core'])}) {pct(r['free_noretr']):12.1f} (n={len(r['free_noretr'])})")

print("\nAdaptive-RAG by route vs dense on the SAME clean questions (judge-free accuracy):")
ada, dense = res["adaptive_rag"], res["dense"]
by_route = collections.defaultdict(list)
for qid, r in ada.items():
    if "_adv_" not in qid and r.get("metrics"):
        by_route[r["trace"].get("adaptive_route")].append(qid)
for route, qids in by_route.items():
    a = [free_correct(q, ada[q]["answer"] or "") for q in qids]; d = [free_correct(q, dense[q]["answer"] or "") for q in qids]
    a = [x for x in a if x is not None]; d = [x for x in d if x is not None]
    print(f"  {route:10s} n={len(qids):3d}  adaptive={pct(a):5.1f}%  dense={pct(d):5.1f}%")

out = ROOT / "data/paper_assets/v1_audit"
out.mkdir(parents=True, exist_ok=True)
with open(out / "v1_rescored_free.json", "w", encoding="utf-8") as f:
    json.dump({a: {k: pct(v) for k, v in r.items()} for a, r in rows.items()}, f, indent=1)
print(f"\nwrote {out / 'v1_rescored_free.json'}")
