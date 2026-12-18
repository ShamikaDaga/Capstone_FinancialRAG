"""Retrieval-only evaluation (ZERO LLM calls): the retrieval component of every architecture that
can be run without an LLM, with and without the entity/year scoping layer.

Scores, per system: doc-level recall / MRR / unique-source precision against the gold
relevant_sources, and passage-level evidence recall / evidence MRR against the gold evidence
strings (does the retrieved TEXT contain the answer, not merely the right report).

    python scripts/evaluate_retrieval_only.py            # dense, bm25, hybrid_rerank (+raptor if built)
    python scripts/evaluate_retrieval_only.py --split test
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core import config  # noqa: E402
from app.evaluation.evaluator import load_gold_questions  # noqa: E402
from app.evaluation.metrics_engine import (  # noqa: E402
    evidence_recall, evidence_rr, precision_at_k, recall_at_k, reciprocal_rank,
)
from app.indexing import stores  # noqa: E402
from app.pipelines.baselines import BM25Pipeline, DensePipeline, HybridRerankPipeline  # noqa: E402
from app.pipelines.structural import RAPTOR_DIR, RaptorPipeline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default=None, choices=[None, "dev", "test"])
    ap.add_argument("--json", default=None, help="write per-question rows here")
    args = ap.parse_args()

    qs = [q for q in load_gold_questions() if q["requires_retrieval"] and q["answerable"]]
    if args.split:
        qs = [q for q in qs if q["split"] == args.split]
    print(f"{len(qs)} retrieval-required answerable questions (split={args.split or 'all'})\n")

    systems = {"bm25": BM25Pipeline, "dense": DensePipeline, "hybrid_rerank": HybridRerankPipeline}
    # RAPTOR only when every document's tree is built (a partial tree would silently understate it)
    systems["raptor"] = RaptorPipeline         # per-document trees if complete, else the legacy global tree

    report, rows_out = {}, []
    for scoped in (False, True):
        stores._ENTITY_FILTER = scoped
        for name, cls in systems.items():
            p = cls()
            agg = defaultdict(list)
            for q in qs:
                ret = p.retrieve(q["question"])
                srcs = [r.source for r in ret]
                texts = [r.text for r in ret]
                row = {
                    "doc_recall": recall_at_k(srcs, q["relevant_sources"]),
                    "doc_mrr": reciprocal_rank(srcs, q["relevant_sources"]),
                    "uniq_precision": precision_at_k(srcs, q["relevant_sources"]),
                    "ev_recall": evidence_recall(texts, q["evidence"]),
                    "ev_mrr": evidence_rr(texts, q["evidence"]),
                }
                for k, v in row.items():
                    if v is not None:
                        agg[k].append(v)
                        agg[f"{k}|{q['split']}"].append(v)
                        agg[f"{k}|{q['source_type']}"].append(v)
                rows_out.append({"scoped": scoped, "system": name, "qid": q["id"], **row})
            mean = lambda k: sum(agg[k]) / len(agg[k]) if agg[k] else float("nan")
            key = f"{name}{'+scope' if scoped else ''}"
            report[key] = {k.split('|')[0] + ("|" + k.split('|')[1] if "|" in k else ""): mean(k) for k in agg}
            print(f"{key:20s} doc_recall={mean('doc_recall'):.3f} doc_mrr={mean('doc_mrr'):.3f} "
                  f"uniq_prec={mean('uniq_precision'):.3f} | EVIDENCE recall={mean('ev_recall'):.3f} mrr={mean('ev_mrr'):.3f} "
                  f"| ev_recall dev={mean('ev_recall|dev'):.3f} test={mean('ev_recall|test'):.3f}", flush=True)
    stores._ENTITY_FILTER = True
    print("\nevidence recall by source type (scoped):")
    for name in systems:
        r = report[f"{name}+scope"]
        print(f"  {name:14s}", {k.split('|')[1]: round(v, 3) for k, v in r.items() if k.startswith("ev_recall|") and k.split("|")[1] not in ("dev", "test")})
    if args.json:
        Path(args.json).write_text(json.dumps(rows_out), encoding="utf-8")


if __name__ == "__main__":
    main()
