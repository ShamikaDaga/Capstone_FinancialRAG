"""Free (no LLM) sweep for the shared design knob that decides how much evidence reaches the generator:
hybrid_rerank with RRF pool P in {32, 64} and cross-encoder top-k in {8, 12, 16}. Passage-level evidence recall,
original core questions (dev / test) and the held-out extension. k=8, pool=32 is the published configuration.
    python scripts/hybrid_k_sweep.py
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core import config
from app.evaluation.metrics_engine import evidence_recall
from app.indexing.stores import build_or_load_bundle
from app.pipelines.baselines import _ce_predict

def load(p):
    return [q for q in json.loads(Path(p).read_text(encoding="utf-8")) if q.get("requires_retrieval", True) and q.get("answerable", True)]

sets = {"orig": load(ROOT / "data/testsets/indian_fin_qa_gold.json"), "ext": load(ROOT / "data/testsets/indian_fin_qa_gold_ext.json")}
b = build_or_load_bundle()
res = {}
for pool in (32, 64):
    rows = {n: [] for n in sets}
    for n, qs in sets.items():
        for q in qs:
            sc = {}
            byid = {}
            for lst in (b.bm25_search(q["question"], pool), b.dense_search(q["question"], pool)):
                for r, (c, _) in enumerate(lst, 1):
                    sc[c.chunk_id] = sc.get(c.chunk_id, 0) + 1 / (config.RRF_K + r); byid[c.chunk_id] = c
            ids = sorted(sc, key=sc.get, reverse=True)[:pool]
            cands = [byid[i] for i in ids]
            ce = _ce_predict([[q["question"], c.text] for c in cands]) if cands else []
            order = sorted(range(len(cands)), key=lambda i: ce[i], reverse=True)
            row = {"split": q["split"]}
            for k in (8, 12, 16):
                row[k] = evidence_recall([cands[i].text for i in order[:k]], q["evidence"])
            rows[n].append(row)
    for n, rr in rows.items():
        for k in (8, 12, 16):
            f = lambda sel: sum(r[k] for r in rr if sel(r) and r[k] is not None) / max(1, sum(1 for r in rr if sel(r) and r[k] is not None))
            res[f"{n}|pool{pool}|k{k}"] = dict(all=f(lambda r: True), dev=f(lambda r: r["split"] == "dev"), test=f(lambda r: r["split"] != "dev"))
            print(f"{n:5s} pool={pool:2d} k={k:2d}  evidence recall all={res[f'{n}|pool{pool}|k{k}']['all']:.3f} dev={res[f'{n}|pool{pool}|k{k}']['dev']:.3f} test={res[f'{n}|pool{pool}|k{k}']['test']:.3f}", flush=True)
(ROOT / "data/paper_assets/hybrid_k_sweep.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
