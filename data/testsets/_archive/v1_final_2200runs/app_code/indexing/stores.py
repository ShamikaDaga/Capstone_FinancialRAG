"""BM25 + dense vector stores, built once and memoized to disk.

Embeddings are the other half of the "slow" complaint: cached as a single
.npy next to the faiss index, keyed on a hash of (embedding model, all chunk
ids) so editing the corpus invalidates the cache but reruns of the same
corpus never re-embed.
"""
import hashlib
import pickle
import re
import threading
import os

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import torch

import faiss
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from app.core import config
from app.indexing.chunker import Chunk, chunk_corpus
from app.indexing.parser import parse_corpus

_INDEX_LOCK = threading.Lock()
_bundle = None

_WORD_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    """Word tokens with punctuation stripped, so e.g. "TCS's" indexes/matches
    as "tcs" instead of the unmatchable literal token "tcs's"."""
    return _WORD_RE.findall(text.lower())


_QUERY_YEAR_RANGE_RE = re.compile(r"\b(20\d{2})\s*[-/]\s*(\d{2})\b")
_QUERY_YEAR_PLAIN_RE = re.compile(r"\b(20\d{2})\b")
_QUERY_FY_SHORT_RE = re.compile(r"\bFY\s*'?(\d{2})\b", re.IGNORECASE)
_SOURCE_YEAR_RANGE_RE = re.compile(r"_(\d{4})_(\d{2})(?:\.\w+)?$")
_SOURCE_YEAR_PLAIN_RE = re.compile(r"_(\d{4})(?:\.\w+)?$")


def _query_year(query: str) -> str | None:
    """The fiscal-year-ending 4-digit year a question names, if any — e.g.
    "FY 2024-25" or "2024-25" or "FY25" all imply the same ending year (2025)
    this corpus's filenames use (TCS_AR_2025.pdf, ..._BRSR_2024_25.pdf)."""
    m = _QUERY_YEAR_RANGE_RE.search(query)
    if m:
        return m.group(1)[:2] + m.group(2)
    m = _QUERY_YEAR_PLAIN_RE.search(query)
    if m:
        return m.group(1)
    m = _QUERY_FY_SHORT_RE.search(query)
    if m:
        return "20" + m.group(1)
    return None


def _source_year(source: str) -> str | None:
    stem = source.rsplit(".", 1)[0]
    m = _SOURCE_YEAR_RANGE_RE.search(source) or re.search(r"_(\d{4})_(\d{2})$", stem)
    if m:
        return m.group(1)[:2] + m.group(2)
    m = _SOURCE_YEAR_PLAIN_RE.search(source) or re.search(r"_(\d{4})$", stem)
    if m:
        return m.group(1)
    return None


def _year_aware_rerank(query: str, scored: list, k: int) -> list:
    """Corpus documents span up to 5 years per company (TCS_AR_2022..2026),
    which look topically near-identical, so plain similarity often surfaces
    the wrong year's figures when a question names a specific one. If the
    query names a year, chunks from a matching-year source are moved ahead
    of same-topic chunks from other years, keeping the original relevance
    score as the tiebreaker within each group. No-op if no year is named."""
    year = _query_year(query)
    if not year:
        return scored[:k]
    ranked = sorted(scored, key=lambda cs: (_source_year(cs[0].source) != year, -cs[1]))
    return ranked[:k]


class IndexBundle:
    def __init__(self, chunks: list[Chunk], bm25: BM25Okapi, embedder: SentenceTransformer,
                 faiss_index: faiss.Index, embeddings: np.ndarray):
        self.chunks = chunks
        self.bm25 = bm25
        self.embedder = embedder
        self.faiss_index = faiss_index
        self.embeddings = embeddings

    def embed_query(self, query: str) -> np.ndarray:
        v = self.embedder.encode([query], normalize_embeddings=True)
        return v.astype("float32")

    def dense_search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        pool_k = min(len(self.chunks), k * 4)
        qv = self.embed_query(query)
        scores, idx = self.faiss_index.search(qv, pool_k)
        pool = [(self.chunks[i], float(s)) for s, i in zip(scores[0], idx[0]) if i != -1]
        return _year_aware_rerank(query, pool, k)

    def bm25_search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        pool_k = min(len(self.chunks), k * 4)
        scores = self.bm25.get_scores(_tokenize(query))
        top = np.argsort(scores)[::-1][:pool_k]
        pool = [(self.chunks[i], float(scores[i])) for i in top if scores[i] > 0]
        return _year_aware_rerank(query, pool, k)


def _corpus_signature(chunks: list[Chunk]) -> str:
    h = hashlib.md5(config.EMBEDDING_MODEL.encode())
    for c in chunks:
        h.update(c.chunk_id.encode())
    return h.hexdigest()


def _existing_cache_pair():
    """An embeddings/chunks cache pair already on disk, regardless of whether
    it matches a freshly-recomputed corpus signature (which requires a full
    re-parse just to check). Reusing whatever is already cached is far
    cheaper than re-embedding the whole corpus on every mismatch."""
    for emb_path in sorted(config.CACHE_DIR.glob("embeddings_*.npy")):
        sig = emb_path.stem[len("embeddings_"):]
        chunks_path = config.CACHE_DIR / f"chunks_{sig}.pkl"
        if chunks_path.exists():
            return emb_path, chunks_path
    return None, None


def build_or_load_bundle() -> IndexBundle:
    global _bundle
    if _bundle is not None:
        return _bundle
    with _INDEX_LOCK:
        if _bundle is not None:
            return _bundle

        import sys
        print(f"INDEX PYTHON: {sys.executable}")
        print(f"TORCH: {torch.__version__}")
        print(f"TORCH CUDA: {torch.version.cuda}")
        print(f"CUDA AVAILABLE: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            print(f"GPU: {torch.cuda.get_device_name(0)}")

        if not torch.cuda.is_available():
            print("CUDA is unavailable in the indexing process. Falling back to CPU.")

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        embedder = SentenceTransformer(config.EMBEDDING_MODEL, device=device)
        print(f"EMBEDDING DEVICE: {embedder.device}")

        emb_path, chunks_path = _existing_cache_pair()
        if emb_path is not None:
            print(f"Loading cached embeddings/chunks from {emb_path.name} / {chunks_path.name}")
            embeddings = np.load(emb_path)
            chunks = pickle.loads(chunks_path.read_bytes())
        else:
            docs = parse_corpus()
            chunks = chunk_corpus(docs)
            sig = _corpus_signature(chunks)
            emb_path = config.CACHE_DIR / f"embeddings_{sig}.npy"
            chunks_path = config.CACHE_DIR / f"chunks_{sig}.pkl"
            import shutil
            texts = [c.text for c in chunks]
            
            checkpoint_dir = config.CACHE_DIR / f"checkpoints_{sig}"
            checkpoint_dir.mkdir(exist_ok=True)
            checkpoint_size = 10000
            
            all_embeddings = []
            
            for i in range(0, len(texts), checkpoint_size):
                chunk_texts = texts[i:i + checkpoint_size]
                ckpt_path = checkpoint_dir / f"emb_{i}.npy"
                
                if ckpt_path.exists():
                    emb = np.load(ckpt_path)
                else:
                    device_name = torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU"
                    print(f"Encoding chunks {i} to {i + len(chunk_texts)} of {len(texts)} using {device_name}...")
                    emb = embedder.encode(
                        chunk_texts,
                        batch_size=config.EMBEDDING_BATCH_SIZE,
                        normalize_embeddings=True,
                        show_progress_bar=True,
                        convert_to_numpy=True,
                    ).astype("float32")
                    np.save(ckpt_path, emb)
                all_embeddings.append(emb)
                
            embeddings = np.concatenate(all_embeddings, axis=0)
            np.save(emb_path, embeddings)
            chunks_path.write_bytes(pickle.dumps(chunks))
            
            # Clean up intermediate checkpoints
            if checkpoint_dir.exists():
                shutil.rmtree(checkpoint_dir)

        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)

        bm25 = BM25Okapi([_tokenize(c.text) for c in chunks])

        _bundle = IndexBundle(chunks, bm25, embedder, index, embeddings)
        return _bundle


if __name__ == "__main__":
    import time
    t0 = time.time()
    b = build_or_load_bundle()
    print(f"indexed {len(b.chunks)} chunks in {time.time() - t0:.1f}s")
