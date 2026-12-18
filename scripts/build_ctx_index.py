"""Context-header index (task: improve retrieval WITHOUT touching the published indexes).

Same chunks, same ids; for EMBEDDING and BM25 only, each chunk is prefixed with a header built from its source path:
"<company folder> | <document type> | FY<year> | <file name>". The text returned to the LLM is unchanged.
Outputs go to data/cache/ctx/ (embeddings are checkpointed; resumable). Select it at run time with INDEX_VARIANT=ctx.

    python scripts/build_ctx_index.py --time 512     # time a 512-chunk batch only
    python scripts/build_ctx_index.py                # full build (CPU, resumable)
"""
import argparse, os, pickle, re, sys, time
from pathlib import Path
import numpy as np
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core import config
from app.indexing.stores import _source_year

CTX = config.CACHE_DIR / "ctx"


def header(c) -> str:
    src = c.source
    parts = src.split("/")
    cat = parts[0]
    if "Annual_Reports" in cat: dt = "annual report"
    elif "BRSR" in cat: dt = "BRSR sustainability report"
    elif "Regulators" in cat: dt = "regulator report"
    else: dt = "dataset"
    y = _source_year(src)
    return f"{c.company} | {dt} | {('FY' + y) if y else ''} | {parts[-1]}\n"


def load_chunks():
    pk = sorted(config.CACHE_DIR.glob("chunks_*.pkl"))[0]
    return pickle.loads(pk.read_bytes())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--time", type=int, default=0); a = ap.parse_args()
    from sentence_transformers import SentenceTransformer
    import torch
    chunks = load_chunks()
    print(len(chunks), "chunks; example header:", header(chunks[1000]).strip())
    m = SentenceTransformer(config.EMBEDDING_MODEL, device="cpu")
    texts = [header(c) + c.text for c in chunks]
    if a.time:
        t = time.time(); m.encode(texts[:a.time], batch_size=config.EMBEDDING_BATCH_SIZE, normalize_embeddings=True)
        dt = time.time() - t; print(f"{a.time} chunks in {dt:.1f}s -> full build ~{dt / a.time * len(texts) / 3600:.1f} h"); return
    CTX.mkdir(exist_ok=True)
    step = 10000
    for i in range(0, len(texts), step):
        f = CTX / f"emb_{i}.npy"
        if f.exists(): continue
        t = time.time()
        e = m.encode(texts[i:i + step], batch_size=config.EMBEDDING_BATCH_SIZE, normalize_embeddings=True).astype("float32")
        np.save(f, e); print(f"{i}/{len(texts)} {time.time() - t:.0f}s", flush=True)
    emb = np.concatenate([np.load(CTX / f"emb_{i}.npy") for i in range(0, len(texts), step)])
    assert emb.shape[0] == len(chunks)
    np.save(CTX / "embeddings.npy", emb)
    # BM25 over header-prefixed text (same builder as the published index)
    from app.indexing.stores import SparseBM25, _tokenize
    import scipy.sparse as sp
    from sklearn.feature_extraction.text import CountVectorizer
    cv = CountVectorizer(tokenizer=_tokenize, lowercase=False, token_pattern=None, dtype=np.float32)
    x = cv.fit_transform(texts).tocsr(); n = x.shape[0]
    dl = np.asarray(x.sum(axis=1)).ravel(); avgdl = dl.mean()
    df = np.bincount(x.indices, minlength=x.shape[1]).astype(np.float64)
    idf = np.log(n - df + 0.5) - np.log(df + 0.5); idf = np.where(idf < 0, SparseBM25.EPS * idf.mean(), idf)
    rows = np.repeat(np.arange(n), np.diff(x.indptr)); f = x.data
    x.data = (idf[x.indices] * f * (SparseBM25.K1 + 1) / (f + SparseBM25.K1 * (1 - SparseBM25.B + SparseBM25.B * dl[rows] / avgdl))).astype(np.float32)
    sp.save_npz(CTX / "bm25sparse.npz", x.tocsc()); (CTX / "bm25sparse.vocab.pkl").write_bytes(pickle.dumps(cv.vocabulary_))
    print("done")

if __name__ == "__main__":
    main()
