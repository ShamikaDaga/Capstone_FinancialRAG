"""Free (no LLM) diagnosis: at which STAGE is the gold evidence lost?

For every retrieval-required answerable question (original 83 + extension 51) and every evidence group, find the gold chunks
(chunks of the relevant sources that contain the evidence string, using the benchmark's own normaliser), then record the best rank of a gold
chunk in: scoped BM25 list, scoped dense list, the RRF pool (32), and the cross-encoder order of a 64-candidate pool.
A question is "missed at k" if some evidence group has no gold chunk in the final top-k.

    python scripts/retrieval_failure_analysis.py        # -> data/paper_assets/retrieval_failures.csv + printed summary
"""
import json, os, sys
from pathlib import Path
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import pandas as pd
from app.core import config
from app.evaluation.metrics_engine import _norm
from app.indexing.stores import build_or_load_bundle
from app.pipelines.baselines import _ce_predict

K_FINAL = 16
b = build_or_load_bundle()
by_src = {}
for c in b.chunks:
    by_src.setdefault(c.source, []).append(c)
norm_cache = {}


def gold_chunks(q):
    """chunk_id sets, one per evidence group."""
    out = []
    for grp in q["evidence"]:
        ids = set()
        for s in q["relevant_sources"]:
            for c in by_src.get(s, []):
                t = norm_cache.get(c.chunk_id)
                if t is None:
                    t = norm_cache[c.chunk_id] = _norm(c.text)
                if any(_norm(a) in t for a in grp):
                    ids.add(c.chunk_id)
        out.append(ids)
    return out


def best_rank(order_ids, gold):
    for r, cid in enumerate(order_ids, 1):
        if cid in gold:
            return r
    return None


rows = []
for gp in ("indian_fin_qa_gold.json", "indian_fin_qa_gold_ext.json"):
    for q in json.loads((ROOT / "data/testsets" / gp).read_text(encoding="utf-8")):
        if not (q.get("requires_retrieval", True) and q.get("answerable", True)) or not q["evidence"]:
            continue
        gcs = gold_chunks(q)
        bm = [c.chunk_id for c, _ in b.bm25_search(q["question"], 200)]
        de = [c.chunk_id for c, _ in b.dense_search(q["question"], 200)]
        sc, byid = {}, {}
        for lst in (b.bm25_search(q["question"], 64), b.dense_search(q["question"], 64)):
            for r, (c, _) in enumerate(lst, 1):
                sc[c.chunk_id] = sc.get(c.chunk_id, 0) + 1 / (config.RRF_K + r); byid[c.chunk_id] = c
        pool = [byid[i] for i in sorted(sc, key=sc.get, reverse=True)[:64]]
        ce = _ce_predict([[q["question"], c.text] for c in pool]) if pool else []
        ce_order = [pool[i].chunk_id for i in sorted(range(len(pool)), key=lambda i: ce[i], reverse=True)]
        rrf32 = [c.chunk_id for c in pool[:32]]
        for gi, g in enumerate(gcs):
            rows.append(dict(qid=q["id"], split=q["split"], source_type=q["source_type"], category=q["category"], group=gi,
                             n_gold_chunks=len(g), numeric=any(ch.isdigit() for ch in q["evidence"][gi][0]),
                             tabular="|" in q["evidence"][gi][0], bm25_rank=best_rank(bm, g), dense_rank=best_rank(de, g),
                             rrf32_rank=best_rank(rrf32, g), ce_rank_pool64=best_rank(ce_order, g)))
        print(q["id"], end=" ", flush=True)
df = pd.DataFrame(rows)
df.to_csv(ROOT / "data/paper_assets/retrieval_failures.csv", index=False)


def stage(r):
    if r.n_gold_chunks == 0:
        return "gold chunk not found (chunking splits the evidence)"
    if pd.notna(r.ce_rank_pool64) and r.ce_rank_pool64 <= K_FINAL:
        return "ok (in final top-16)"
    if pd.notna(r.ce_rank_pool64):
        return "in 64-pool but cross-encoder ranks it below 16"
    if pd.notna(r.bm25_rank) or pd.notna(r.dense_rank):
        return "in a retriever's top-200 but not in the 64-candidate RRF pool"
    return "not in either retriever's top-200 (candidate generation failure)"


df["stage"] = df.apply(stage, axis=1)
print("\n\n=== evidence groups by stage (all 134 core questions) ===")
print(df.stage.value_counts().to_string())
bad = df[~df.stage.str.startswith("ok")]
print("\n=== misses by source type ===\n", bad.source_type.value_counts().to_string())
print("\n=== misses: numeric-evidence vs other ===\n", bad.numeric.value_counts().to_string())
print("\n=== misses by stage x source type ===\n", pd.crosstab(bad.stage, bad.source_type).to_string())
print("\ngroups total", len(df), "missed", len(bad))
