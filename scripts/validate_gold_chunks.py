"""Chunk-level gold validation (no API, no index load): each evidence group must lie INSIDE a single chunk of one of the
question's relevant sources, because retrieval returns whole chunks. Chunks are re-created with the benchmark's own chunker
(512 words, 10% overlap) from the cached parsed text, so ids/boundaries match the stored index.

    python scripts/validate_gold_chunks.py data/testsets/indian_fin_qa_gold_ext.json [more.json ...]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
import find_fact as ff  # noqa: E402
from app.evaluation.metrics_engine import _norm  # noqa: E402
from app.indexing.chunker import chunk_text  # noqa: E402

idx = ff.build_index()
cache = {}


def chunks_of(src):
    if src not in cache:
        cache[src] = [_norm(c) for c in chunk_text(ff.load_text(idx[src]))]
    return cache[src]


tot_bad = 0
for gp in sys.argv[1:]:
    gold = json.loads(Path(gp).read_text(encoding="utf-8"))
    bad = []
    n_groups = 0
    for q in gold:
        for grp in q.get("evidence", []):
            n_groups += 1
            ok = any(_norm(alt) in c for alt in grp for s in q["relevant_sources"] if s in idx for c in chunks_of(s))
            if not ok:
                bad.append((q["id"], grp))
    print(f"{Path(gp).name}: {len(gold)} questions, {n_groups} evidence groups, {len(bad)} NOT inside a single chunk")
    for b in bad:
        print("   ", b)
    tot_bad += len(bad)
sys.exit(1 if tot_bad else 0)
