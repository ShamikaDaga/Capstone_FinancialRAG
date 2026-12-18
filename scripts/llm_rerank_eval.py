"""LLM listwise re-ranking over the hybrid candidate pool: offline evidence-recall study (small paid experiment, hard-capped).

Motivation (scripts/retrieval_failure_analysis.py): of the evidence groups the 16-passage hybrid misses, most ARE in the RRF/cross-encoder pool but ranked
too low by the cross-encoder. Here an LLM (reranker role, openai/gpt-oss-120b, temperature 0) reads the numbered candidate passages in cross-encoder order
and returns the ids of the 16 most likely to contain the answer. Compared with the cross-encoder order on passage-level evidence recall @8/@12/@16,
original questions (dev / test) and the extension. Cap via MAX_SPEND_USD.

    MAX_SPEND_USD=1.5 python scripts/llm_rerank_eval.py --pool 32
"""
import argparse, json, os, re, sys
from pathlib import Path
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core import config, llm
from app.evaluation.metrics_engine import evidence_recall
from app.indexing.stores import build_or_load_bundle
from app.pipelines.baselines import _ce_predict

RERANK_MODEL = "openai/gpt-oss-120b"
SYSTEM = ("You select evidence passages for a financial question-answering system. Given a question and numbered passages from Indian company "
          "annual reports, BRSR reports, regulator reports or review datasets, return the numbers of the passages that most likely contain the exact "
          "figure or fact needed to answer the question (prefer the fiscal year and entity the question names; for dataset questions prefer the row "
          "of the named entity). Respond with ONLY JSON: {\"ranking\": [n1, n2, ...]} listing at most 16 passage numbers, best first.")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pool", type=int, default=32); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    b = build_or_load_bundle()
    out_path = ROOT / "data/paper_assets/llm_rerank_eval.json"
    res = json.loads(out_path.read_text()) if out_path.exists() else {}
    rows = []
    for gp in ("indian_fin_qa_gold.json", "indian_fin_qa_gold_ext.json"):
        for q in json.loads((ROOT / "data/testsets" / gp).read_text(encoding="utf-8")):
            if q.get("requires_retrieval", True) and q.get("answerable", True) and q["evidence"]:
                rows.append(q)
    if a.limit:
        rows = rows[:a.limit]
    for q in rows:
        key = f"pool{a.pool}|{q['id']}"
        if key in res:
            continue
        sc, byid = {}, {}
        for lst in (b.bm25_search(q["question"], a.pool), b.dense_search(q["question"], a.pool)):
            for r, (c, _) in enumerate(lst, 1):
                sc[c.chunk_id] = sc.get(c.chunk_id, 0) + 1 / (config.RRF_K + r); byid[c.chunk_id] = c
        pool = [byid[i] for i in sorted(sc, key=sc.get, reverse=True)[:a.pool]]
        ce = _ce_predict([[q["question"], c.text] for c in pool])
        order = [pool[i] for i in sorted(range(len(pool)), key=lambda i: ce[i], reverse=True)]
        user = f"Question: {q['question']}\n\n" + "\n\n".join(f"[{i + 1}] ({c.source})\n{c.text}" for i, c in enumerate(order))
        try:
            txt = llm.complete(SYSTEM, user, max_tokens=300, model=RERANK_MODEL)
            m = re.search(r"\{.*\}", txt, re.S)
            ids = [int(x) for x in json.loads(m.group(0))["ranking"] if 1 <= int(x) <= len(order)]
        except llm.SpendCapExceeded:
            print("SPEND CAP reached; stopping (resumable)"); break
        except (ValueError, KeyError, TypeError, AttributeError):
            ids = []
        seen, llm_order = set(), []
        for i in ids:
            if i not in seen:
                seen.add(i); llm_order.append(order[i - 1])
        rest = [c for i, c in enumerate(order, 1) if i not in seen]          # unranked passages keep cross-encoder order behind the LLM's picks
        final = llm_order + rest
        rec = {}
        for k in (8, 12, 16):
            rec[f"ce@{k}"] = evidence_recall([c.text for c in order[:k]], q["evidence"])
            rec[f"llm@{k}"] = evidence_recall([c.text for c in final[:k]], q["evidence"])
        rec.update(split=q["split"], parsed=len(ids))
        res[key] = rec
        out_path.write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(q["id"], rec["ce@8"], rec["llm@8"], rec["ce@16"], rec["llm@16"], f"${llm.get_spend()['usd']:.2f}", flush=True)
    sp = llm.get_spend(); print(f"spend ${sp['usd']:.2f}")
    import pandas as pd
    d = pd.DataFrame([dict(v, qid=k.split("|")[1]) for k, v in res.items() if k.startswith(f"pool{a.pool}|")])
    d["set"] = d.qid.map(lambda x: "ext" if int(x[1:]) >= 104 else ("dev" if int(x[1:]) <= 40 else "test"))
    for name, sel in (("original 83", d.set != "ext"), ("  dev", d.set == "dev"), ("  test", d.set == "test"), ("extension", d.set == "ext")):
        s = d[sel]
        print(f"{name:12s} n={len(s):3d} " + " ".join(f"{c}={s[c].mean():.3f}" for c in ["ce@8", "llm@8", "ce@12", "llm@12", "ce@16", "llm@16"]))


if __name__ == "__main__":
    main()
