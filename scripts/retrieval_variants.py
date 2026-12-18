"""Free (no LLM, no API) study of retrieval improvements on the shared search layer.

Variants are chosen on the DEV questions (q01-q40) and confirmed on the held-out TEST questions
(q41-q103), so a variant that only helps dev is exposed.

  bm25 / dense          scoped single retrievers (current)
  rrf                   scoped BM25 + dense fused by reciprocal rank fusion, no reranker
  rrf+minilm            current hybrid_rerank (MiniLM cross-encoder)
  rrf+bge               RRF pool reranked by BAAI/bge-reranker-base
  rrf+nbr               RRF top-8 plus the +-1 neighbouring chunks of its top-3 (context grows to <=14)
  recall@k curve        k = 4, 8, 12, 16, 24 for bm25 / dense / rrf

    python scripts/retrieval_variants.py
"""
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

os.environ["GROQ_API_KEY"] = ""           # retrieval only: make any accidental LLM call impossible
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sentence_transformers import CrossEncoder  # noqa: E402

from app.core import config  # noqa: E402
from app.evaluation.evaluator import load_gold_questions  # noqa: E402
from app.evaluation.metrics_engine import evidence_recall, evidence_rr, recall_at_k  # noqa: E402
from app.indexing.stores import build_or_load_bundle  # noqa: E402

RRF_K = config.RRF_K


def rrf(bundle, query, pool_k):
    bm = bundle.bm25_search(query, pool_k)
    de = bundle.dense_search(query, pool_k)
    score, chunk = {}, {}
    for lst in (bm, de):
        for rank, (c, _) in enumerate(lst, start=1):
            score[c.chunk_id] = score.get(c.chunk_id, 0.0) + 1.0 / (RRF_K + rank)
            chunk[c.chunk_id] = c
    order = sorted(score, key=score.get, reverse=True)
    return [chunk[i] for i in order]


def main():
    bundle = build_or_load_bundle()
    qs = [q for q in load_gold_questions() if q["requires_retrieval"] and q["answerable"]]
    index_of = {c.chunk_id: i for i, c in enumerate(bundle.chunks)}
    t0 = time.time()
    print("loading rerankers...", flush=True)
    minilm = CrossEncoder(config.CROSS_ENCODER_MODEL)
    try:
        bge = CrossEncoder("BAAI/bge-reranker-base", max_length=512)
    except Exception as e:                     # offline / download problem: skip that variant
        bge = None
        print("bge-reranker-base unavailable:", str(e)[:120])

    res = defaultdict(lambda: defaultdict(list))   # variant -> split/metric -> values

    def record(name, q, chunks):
        texts = [c.text for c in chunks]
        er = evidence_recall(texts, q["evidence"])
        rr = evidence_rr(texts, q["evidence"])
        dr = recall_at_k([c.source for c in chunks], q["relevant_sources"])
        for key, v in (("ev", er), ("rr", rr), ("doc", dr)):
            if v is not None:
                res[name][key].append(v)
                res[name][f"{key}|{q['split']}"].append(v)
        res[name]["ctx"].append(len(chunks))

    for n, q in enumerate(qs, 1):
        qt = q["question"]
        for k in (4, 8, 12, 16, 24):
            record(f"bm25@{k}", q, [c for c, _ in bundle.bm25_search(qt, k)])
            record(f"dense@{k}", q, [c for c, _ in bundle.dense_search(qt, k)])
            record(f"rrf@{k}", q, rrf(bundle, qt, k * 4)[:k])
        pool = rrf(bundle, qt, 32)[:32]
        pairs = [[qt, c.text] for c in pool]
        for name, model in (("rrf+minilm", minilm), ("rrf+bge", bge)):
            if model is None or not pool:
                continue
            sc = model.predict(pairs, batch_size=16)
            order = sorted(range(len(pool)), key=lambda i: sc[i], reverse=True)[:8]
            record(name, q, [pool[i] for i in order])
        top8 = rrf(bundle, qt, 32)[:8]
        ext, seen = list(top8), {c.chunk_id for c in top8}
        for c in top8[:3]:
            i = index_of[c.chunk_id]
            for j in (i - 1, i + 1):
                if 0 <= j < len(bundle.chunks) and bundle.chunks[j].source == c.source and bundle.chunks[j].chunk_id not in seen:
                    seen.add(bundle.chunks[j].chunk_id)
                    ext.append(bundle.chunks[j])
        record("rrf+nbr", q, ext)
        if n % 10 == 0:
            print(f"  {n}/{len(qs)} questions, {time.time() - t0:.0f}s", flush=True)

    mean = lambda v: sum(v) / len(v) if v else float("nan")
    print("\nvariant        evidence-recall  (dev / test)   evidence-MRR   doc-recall   context chunks")
    for name in ["bm25@8", "dense@8", "rrf@8", "rrf+minilm", "rrf+bge", "rrf+nbr"]:
        if name not in res:
            continue
        r = res[name]
        print(f"{name:14s} {mean(r['ev']):.3f}            ({mean(r['ev|dev']):.3f} / {mean(r['ev|test']):.3f})   "
              f"{mean(r['rr']):.3f}          {mean(r['doc']):.3f}        {mean(r['ctx']):.1f}")
    print("\nevidence recall vs k (all 83 questions):")
    print("k      " + "  ".join(f"{k:>6d}" for k in (4, 8, 12, 16, 24)))
    for fam in ("bm25", "dense", "rrf"):
        print(f"{fam:6s} " + "  ".join(f"{mean(res[f'{fam}@{k}']['ev']):6.3f}" for k in (4, 8, 12, 16, 24)))
    out = ROOT / "data" / "paper_assets" / "retrieval_variants.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({n: {k: mean(v) for k, v in r.items()} for n, r in res.items()}, indent=1), encoding="utf-8")
    print(f"\nwrote {out}  ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
