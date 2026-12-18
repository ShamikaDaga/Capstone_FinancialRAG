"""Task C offline gate (ZERO LLM calls): does graphrag_scoped / raptor_leafpref retrieve better than graphrag / raptor?

Decision rule (fixed in paper/PREREGISTRATION_v2.1.md section 6, before running this):
  a variant is run with the API only if
    (1) on DEV questions that name a dataset/regulator scope, passage-level evidence recall improves by >= 0.05 (absolute), and
    (2) on TEST questions that name such a scope, it is not lower than the original, and
    (3) on ALL core questions its evidence recall is not lower than the original.
  Questions that name no dataset/regulator scope must retrieve EXACTLY the same chunks as the original (checked).
Extension questions (test_ext) are reported afterwards for confirmation only and never used for the decision.

    python scripts/eval_variants_offline.py [--gold-extra data/testsets/indian_fin_qa_gold_ext.json]
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core import config  # noqa: E402
from app.evaluation.metrics_engine import evidence_recall, evidence_rr, recall_at_k  # noqa: E402
from app.pipelines.structural import (GraphRAGPipeline, GraphRAGScopedPipeline, RaptorLeafPrefPipeline,  # noqa: E402
                                      RaptorPipeline, named_scope_folders)

PAIRS = [("raptor", RaptorPipeline, "raptor_leafpref", RaptorLeafPrefPipeline),
         ("graphrag", GraphRAGPipeline, "graphrag_scoped", GraphRAGScopedPipeline)]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def evaluate(qs, label):
    out = {}
    for orig_name, orig_cls, var_name, var_cls in PAIRS:
        po, pv = orig_cls(), var_cls()
        rows = []
        for q in qs:
            ro, rv = po.retrieve(q["question"]), pv.retrieve(q["question"])
            to, tv = [r.text for r in ro], [r.text for r in rv]
            ids_o, ids_v = [r.chunk_id or r.text[:60] for r in ro], [r.chunk_id or r.text[:60] for r in rv]
            rows.append(dict(
                qid=q["id"], split=q["split"], source_type=q["source_type"], named=bool(named_scope_folders(q["question"])),
                ev_o=evidence_recall(to, q["evidence"]), ev_v=evidence_recall(tv, q["evidence"]),
                rr_o=evidence_rr(to, q["evidence"]), rr_v=evidence_rr(tv, q["evidence"]),
                doc_o=recall_at_k([r.source for r in ro], q["relevant_sources"]), doc_v=recall_at_k([r.source for r in rv], q["relevant_sources"]),
                same=(ids_o == ids_v)))
        out[var_name] = rows
        print(f"\n=== {label}: {orig_name} vs {var_name}  (n={len(rows)})")

        def show(name, sel):
            r = [x for x in rows if sel(x)]
            if not r:
                print(f"  {name:38s} n=0"); return
            print(f"  {name:38s} n={len(r):3d}  ev_recall {mean([x['ev_o'] for x in r]):.3f} -> {mean([x['ev_v'] for x in r]):.3f}   "
                  f"ev_rr {mean([x['rr_o'] for x in r]):.3f} -> {mean([x['rr_v'] for x in r]):.3f}   "
                  f"doc_recall {mean([x['doc_o'] for x in r]):.3f} -> {mean([x['doc_v'] for x in r]):.3f}")
        show("all core", lambda x: True)
        show("dev", lambda x: x["split"] == "dev")
        show("test", lambda x: x["split"] != "dev")
        show("named dataset/regulator scope", lambda x: x["named"])
        show("  named, dev", lambda x: x["named"] and x["split"] == "dev")
        show("  named, test", lambda x: x["named"] and x["split"] != "dev")
        show("review_dataset questions", lambda x: x["source_type"] == "review_dataset")
        show("annual_report questions", lambda x: x["source_type"] == "annual_report")
        show("no named scope", lambda x: not x["named"])
        unchanged = all(x["same"] for x in rows if not x["named"])
        print(f"  questions with NO named scope retrieve identical chunks: {unchanged}  "
              f"({sum(x['same'] for x in rows if not x['named'])}/{sum(not x['named'] for x in rows)})")
    return out


def decide(rows):
    def m(sel, k):
        return mean([x[k] for x in rows if sel(x)])
    dev = lambda x: x["named"] and x["split"] == "dev"        # noqa: E731
    test = lambda x: x["named"] and x["split"] != "dev"       # noqa: E731
    allq = lambda x: True                                     # noqa: E731
    c1 = m(dev, "ev_v") - m(dev, "ev_o") >= 0.05
    c2 = m(test, "ev_v") >= m(test, "ev_o") - 1e-12
    c3 = m(allq, "ev_v") >= m(allq, "ev_o") - 1e-12
    same = all(x["same"] for x in rows if not x["named"])
    return dict(dev_gain_ge_0_05=c1, test_not_lower=c2, all_not_lower=c3, unscoped_identical=same,
                RUN_WITH_API=bool(c1 and c2 and c3 and same))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold-extra", nargs="*", default=[])
    ap.add_argument("--json", default=str(config.ASSETS_DIR / "variants_offline.json"))
    args = ap.parse_args()
    gold = json.loads((config.TESTSETS_DIR / "indian_fin_qa_gold.json").read_text(encoding="utf-8"))
    qs = [q for q in gold if q.get("requires_retrieval", True) and q.get("answerable", True)]
    res = evaluate(qs, "DECISION SET: original core questions")
    decisions = {}
    print("\n===== DECISION (rule fixed before this run) =====")
    for var, rows in res.items():
        decisions[var] = decide(rows)
        print(f"  {var}: {decisions[var]}")
    extra = {}
    for gp in args.gold_extra:
        eq = [q for q in json.loads(Path(gp).read_text(encoding="utf-8")) if q.get("requires_retrieval", True) and q.get("answerable", True)]
        extra[gp] = evaluate(eq, f"CONFIRMATION ONLY (not used to decide): {Path(gp).name}")
    Path(args.json).write_text(json.dumps(dict(decision_rows=res, decisions=decisions, confirmation=extra), indent=1), encoding="utf-8")
    print(f"\nwritten {args.json}")


if __name__ == "__main__":
    main()
