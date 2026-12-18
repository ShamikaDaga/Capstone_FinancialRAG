"""Show what a system actually retrieved for one question (from stored runs; local, no API)."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
arch, qid = sys.argv[1], sys.argv[2]
rec = None
for l in open(ROOT / "data/testsets/benchmark_runs_v2.jsonl", encoding="utf-8"):
    l = l.strip()
    if l:
        r = json.loads(l)
        if r["arch"] == arch and r["qid"] == qid:
            rec = r
print(f"{arch} / {qid}: answer = {(rec['answer'] or '')[:150]!r}")
for x in rec["retrieved"]:
    kind = "chunk" if x.get("chunk_id") else "SUMMARY-NODE"
    print(f"  #{x['rank']} {kind:12s} {x['source'][-60:]:60s} score={x['score']:.3f} | {x['text'][:70]!r}")
