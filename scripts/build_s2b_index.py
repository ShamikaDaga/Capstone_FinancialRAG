"""Small-to-big ("child chunk") dense index, in a separate cache; published indexes untouched.

Each existing 512-word chunk (parent) is cut into 128-word windows with stride 96 (25% overlap). Windows are embedded with the SAME
embedder; at query time a parent's dense score = max(parent embedding score, best child score), and the parent text (unchanged) is what
the generator sees. Aim: numeric highlight boxes / table fragments that are diluted inside a 512-word chunk become findable.
Select with INDEX_VARIANT=s2b. Output: data/cache/s2b/{child_emb_*.npy, child_parent.npy, child_emb.npy}. Resumable.

    python scripts/build_s2b_index.py --time 1024     # timing only
    python scripts/build_s2b_index.py                 # full build
"""
import argparse, os, pickle, sys, time
from pathlib import Path
import numpy as np
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core import config

OUT = config.CACHE_DIR / "s2b"
WIN, STRIDE = 128, 96


def children(text: str):
    w = text.split()
    if len(w) <= WIN:
        return [" ".join(w)]
    out = [" ".join(w[i:i + WIN]) for i in range(0, len(w) - WIN + STRIDE, STRIDE)]
    return [t for t in out if t]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--time", type=int, default=0); a = ap.parse_args()
    from sentence_transformers import SentenceTransformer
    chunks = pickle.loads(sorted(config.CACHE_DIR.glob("chunks_*.pkl"))[0].read_bytes())
    m = SentenceTransformer(config.EMBEDDING_MODEL, device="cpu")
    OUT.mkdir(exist_ok=True)
    if a.time:
        txt = [t for c in chunks[5000:5000 + a.time // 5] for t in children(c.text)][:a.time]
        t0 = time.time(); m.encode(txt, batch_size=config.EMBEDDING_BATCH_SIZE, normalize_embeddings=True)
        dt = time.time() - t0
        n_ch = sum(len(children(c.text)) for c in chunks[::50]) * 50
        print(f"{len(txt)} windows in {dt:.1f}s; ~{n_ch} windows total -> ~{dt / len(txt) * n_ch / 3600:.1f} h"); return
    step = 5000
    parent_of = []
    for i in range(0, len(chunks), step):
        f = OUT / f"child_emb_{i}.npy"
        txt, par = [], []
        for j, c in enumerate(chunks[i:i + step]):
            ch = children(c.text); txt += ch; par += [i + j] * len(ch)
        parent_of.append(np.array(par, dtype=np.int32))
        if f.exists():
            continue
        t0 = time.time()
        e = m.encode(txt, batch_size=config.EMBEDDING_BATCH_SIZE, normalize_embeddings=True).astype("float32")
        np.save(f, e); print(f"{i}/{len(chunks)} parents, {len(txt)} windows, {time.time() - t0:.0f}s", flush=True)
    par = np.concatenate(parent_of); np.save(OUT / "child_parent.npy", par)
    emb = np.concatenate([np.load(OUT / f"child_emb_{i}.npy") for i in range(0, len(chunks), step)])
    assert emb.shape[0] == par.shape[0]
    np.save(OUT / "child_emb.npy", emb)
    print("done", emb.shape)

if __name__ == "__main__":
    main()
