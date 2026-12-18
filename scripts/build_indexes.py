"""One-time, resumable LLM-heavy index builds (RAPTOR trees, GraphRAG graph).

    python scripts/build_indexes.py --raptor [--only CCI_AR_2023_24] [--max-spend 150]
    python scripts/build_indexes.py --graphrag [--max-spend 150]

Both write per-document / per-chunk caches under data/cache, so an interrupted build resumes and
already-built pieces are never re-billed.
"""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raptor", action="store_true")
    ap.add_argument("--graphrag", action="store_true")
    ap.add_argument("--only", default=None, help="RAPTOR: only documents whose path contains this")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--max-spend", type=float, default=None)
    args = ap.parse_args()
    if args.max_spend is not None:
        os.environ["MAX_SPEND_USD"] = str(args.max_spend)
    if args.workers:
        os.environ["BUILD_WORKERS"] = str(args.workers)

    from app.core import llm  # noqa: E402
    from app.pipelines import structural  # noqa: E402

    t0 = time.time()
    if args.raptor:
        if args.only:
            import numpy as np
            from app.indexing.stores import build_or_load_bundle
            b = build_or_load_bundle()
            structural.RAPTOR_DIR.mkdir(parents=True, exist_ok=True)
            by_doc = {}
            for i, c in enumerate(b.chunks):
                if args.only.lower() in c.source.lower():
                    by_doc.setdefault(c.source, []).append(i)
            for s, ix in by_doc.items():
                nodes = structural.build_raptor_doc(b, s, np.array(ix))
                print(f"{s}: {len(ix)} chunks -> {len(nodes)} summary nodes "
                      f"(levels {sorted({n['level'] for n in nodes})}); sample:\n  {nodes[0]['text'][:300]}")
        else:
            print(structural.build_raptor())
    if args.graphrag:
        from app.indexing.stores import build_or_load_bundle
        chunks = structural.graphrag_pilot_chunks(build_or_load_bundle())
        print(f"GraphRAG: {len(chunks)} chunks "
              f"({len({c.source for c in chunks})} documents)", flush=True)
        g = structural.build_graph(chunks=chunks, progress=lambda m: print(m, flush=True))
        print(f"graph: {g['graph'].number_of_nodes()} entities, {g['graph'].number_of_edges()} relations, "
              f"{len(g['communities'])} communities")
    sp = llm.get_spend()
    print(f"done in {time.time() - t0:.0f}s; spend ${sp['usd']:.2f} over {sp['calls']} calls")


if __name__ == "__main__":
    main()
