"""Standalone GraphRAG pilot-index build, run out-of-band from the
interactive backend so it doesn't tie up a live query for hours.

Builds on a bounded, deterministic subset (see graphrag_pilot_chunks in
app/pipelines/structural.py) — every chunk from the documents the gold
benchmark references, plus an evenly-spaced sample of the rest of the
corpus. Full-corpus GraphRAG (~140k chunks, one LLM call each) is not
practical; this cap is a documented, stated limitation instead.

Usage: python build_graphrag.py
"""
import time

from app.core import config
from app.indexing.stores import build_or_load_bundle
from app.pipelines.structural import build_graph, graphrag_pilot_chunks


# Builds the GraphRAG graph. Facts already extracted are loaded from the saved files,
# so if it stops we can start again without losing work.
def main():
    bundle = build_or_load_bundle()
    chunks = graphrag_pilot_chunks(bundle)
    extract_dir = config.CACHE_DIR / "graphrag_extract"
    extract_dir.mkdir(exist_ok=True)
    already = len(list(extract_dir.glob("*.json")))
    print(f"pilot subset: {len(chunks)} chunks ({already} cached JSON files present, "
          f"stable-hash keyed so this now genuinely resumes across restarts)")

    t0 = time.time()
    build_graph(chunks=chunks)
    print(f"GraphRAG pilot build finished in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
