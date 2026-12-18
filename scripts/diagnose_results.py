"""Free, offline diagnostics on data/testsets/benchmark_results.json (no API calls).

Answers the questions a reviewer would ask before trusting the leaderboard:
  1. Where does adaptive_rag's lead come from (per-route accuracy vs. dense on the same questions)?
  2. How often does each architecture refuse ("Insufficient documentation")?
  3. Failure taxonomy: retrieval miss (recall==0) vs. generation miss (recall>0 but wrong).
  4. Precision@K recomputed over *unique* sources (document-level gold + multi-chunk docs makes
     the stored chunk-level precision capped at ~1/K).
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
results = json.loads((ROOT / "data/testsets/benchmark_results.json").read_text(encoding="utf-8"))
gold = {q["id"]: q for q in json.loads((ROOT / "data/testsets/indian_fin_qa_gold.json").read_text(encoding="utf-8"))}


def base_id(qid):
    return qid.split("_adv_")[0]


def refused(ans):
    return "nsufficient documentation" in (ans or "")


print("== 1. adaptive_rag accuracy by route (vs dense on the same questions) ==")
ada, dense = results["adaptive_rag"], results["dense"]
by_route = collections.defaultdict(list)
for qid, r in ada.items():
    by_route[r["trace"].get("adaptive_route")].append(qid)
for route, qids in by_route.items():
    a = sum(bool(ada[q]["metrics"]["correct"]) for q in qids)
    d = sum(bool(dense[q]["metrics"]["correct"]) for q in qids)
    print(f"  {route:10s} n={len(qids):3d}  adaptive={a:3d} ({100*a/len(qids):.1f}%)  dense={d:3d} ({100*d/len(qids):.1f}%)")

print("\n== 1b. questions routed 'direct' (clean gold only) ==")
for qid in by_route.get("direct", []):
    if "_adv_" not in qid:
        q = gold[qid]
        print(f"  {qid} correct={ada[qid]['metrics']['correct']} relevant_sources={len(q.get('relevant_sources', []))} :: {q['question'][:80]}")

print("\n== 2. refusal rate per architecture (all 200 questions) ==")
for arch, v in results.items():
    n_ref = sum(refused(r["answer"]) for r in v.values())
    print(f"  {arch:20s} {100*n_ref/len(v):5.1f}%")

print("\n== 3. failure taxonomy (questions with relevant_sources, clean + adversarial) ==")
print(f"  {'arch':20s} {'correct':>8s} {'retr.miss':>10s} {'gen.miss':>9s}  (gen.miss = relevant doc retrieved but answer wrong)")
for arch, v in results.items():
    c = rm = gm = tot = 0
    for qid, r in v.items():
        m = r["metrics"]
        if m.get("recall_at_k") is None:
            continue
        tot += 1
        if m["correct"]:
            c += 1
        elif m["recall_at_k"] == 0:
            rm += 1
        else:
            gm += 1
    print(f"  {arch:20s} {100*c/tot:7.1f}% {100*rm/tot:9.1f}% {100*gm/tot:8.1f}%")

print("\n== 4. unique-source precision@K (vs stored chunk-level) ==")
for arch, v in results.items():
    stored, uniq = [], []
    for qid, r in v.items():
        rel = set(gold[base_id(qid)].get("relevant_sources", []))
        srcs = r["trace"].get("retrieved_sources", [])
        if not rel or not srcs:
            continue
        stored.append(r["metrics"]["precision_at_k"])
        u = list(dict.fromkeys(srcs))
        uniq.append(len(set(u) & rel) / len(u))
    print(f"  {arch:20s} stored={sum(stored)/len(stored):.3f}  unique-source={sum(uniq)/len(uniq):.3f}")

if "--json" in sys.argv:
    sys.exit(0)
