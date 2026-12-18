"""Retrieval-only evaluation — bm25, dense, hybrid_rerank, raptor.

Calls each pipeline's .retrieve() directly and never .generate()/.run(), so
this makes zero LLM calls and touches no API key. Scores recall@k,
precision@k, and MRR against the gold set's relevant_sources using the same
pure-arithmetic functions the full benchmark uses.

Usage (from repo root or anywhere): python scripts/evaluate_retrieval_only.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core import config  # noqa: E402
from app.evaluation.evaluator import load_gold_questions  # noqa: E402
from app.evaluation.metrics_engine import precision_at_k, reciprocal_rank, recall_at_k  # noqa: E402
from app.pipelines.baselines import BM25Pipeline, DensePipeline, HybridRerankPipeline  # noqa: E402
from app.pipelines.structural import RaptorPipeline  # noqa: E402

PIPELINES = {
    "bm25": BM25Pipeline,
    "dense": DensePipeline,
    "hybrid_rerank": HybridRerankPipeline,
    "raptor": RaptorPipeline,
}


def main():
    questions = load_gold_questions()
    scoreable = [q for q in questions if q.get("relevant_sources")]
    print(f"{len(scoreable)}/{len(questions)} gold questions have relevant_sources to score retrieval against.\n")

    summary = {}
    for name, cls in PIPELINES.items():
        pipeline = cls()
        rows = []
        for q in scoreable:
            retrieved = pipeline.retrieve(q["question"])
            sources = [r.source for r in retrieved]
            rows.append({
                "id": q["id"],
                "recall": recall_at_k(sources, q["relevant_sources"]),
                "precision": precision_at_k(sources, q["relevant_sources"], config.TOP_K),
                "rr": reciprocal_rank(sources, q["relevant_sources"]),
                "hit": bool(set(sources) & set(q["relevant_sources"])),
            })
        avg = lambda key: sum(r[key] for r in rows) / len(rows) if rows else 0.0
        summary[name] = {
            "recall_at_k": avg("recall"),
            "precision_at_k": avg("precision"),
            "mrr": avg("rr"),
            "hit_rate": sum(1 for r in rows if r["hit"]) / len(rows) if rows else 0.0,
            "rows": rows,
        }
        print(f"[{name}] recall@{config.TOP_K}={summary[name]['recall_at_k']:.2f}  "
              f"precision@{config.TOP_K}={summary[name]['precision_at_k']:.2f}  "
              f"mrr={summary[name]['mrr']:.2f}  hit_rate={summary[name]['hit_rate']:.2f}")
        misses = [r["id"] for r in rows if not r["hit"]]
        if misses:
            print(f"    missed: {misses}")

    return summary


if __name__ == "__main__":
    main()
