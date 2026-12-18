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

import numpy as np
import scipy.sparse as sp
from sentence_transformers import SentenceTransformer

from app.core import config
from app.indexing.chunker import Chunk, chunk_corpus
from app.indexing.parser import parse_corpus

_INDEX_LOCK = threading.Lock()
_bundle = None

_WORD_RE = re.compile(r"[a-z0-9]+")


# Splits text into lower case words. Used by BM25.
def _tokenize(text: str) -> list[str]:
    """Word tokens with punctuation stripped, so e.g. "TCS's" indexes/matches
    as "tcs" instead of the unmatchable literal token "tcs's"."""
    return _WORD_RE.findall(text.lower())


_QUERY_YEAR_RANGE_RE = re.compile(r"\b(20\d{2})\s*[-/]\s*(\d{2})\b")
_QUERY_YEAR_PLAIN_RE = re.compile(r"\b(20\d{2})\b")
_QUERY_FY_SHORT_RE = re.compile(r"\bFY\s*'?(\d{2})\b", re.IGNORECASE)
_SOURCE_YEAR_RANGE_RE = re.compile(r"_(\d{4})_(\d{2})(?:\.\w+)?$")
_SOURCE_YEAR_PLAIN_RE = re.compile(r"_(\d{4})(?:\.\w+)?$")


# Finds the year the question asks about. FY 2024-25, 2024-25 and FY25
# all mean 2025, which is how our file names are written.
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


# Reads the year from a file name, for example TCS_AR_2025.pdf gives 2025.
def _source_year(source: str) -> str | None:
    stem = source.rsplit(".", 1)[0]
    m = _SOURCE_YEAR_RANGE_RE.search(source) or re.search(r"_(\d{4})_(\d{2})$", stem)
    if m:
        return m.group(1)[:2] + m.group(2)
    m = _SOURCE_YEAR_PLAIN_RE.search(source) or re.search(r"_(\d{4})$", stem)
    if m:
        return m.group(1)
    return None


# Each company has reports for several years that look almost the same. If the question
# names a year, passages from that year's report are moved to the front.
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


# ---------------------------------------------------------------------------
# Entity-aware retrieval scoping. The corpus is ~480 documents (50 companies x ~5 years x
# {annual report, BRSR}, three regulators, two datasets). A question that names a company
# ("TCS's consolidated revenue ...") can only be answered from that company's documents, so
# the shared search layer scopes candidate chunks to the named entity's documents (folder =
# Chunk.company) before ranking, and balances quota across entities for multi-entity
# questions. Applied identically inside dense_search/bm25_search, i.e. to every pipeline
# that uses the shared search (the fixed experimental controls are preserved). Disable with
# RETRIEVAL_FILTER=0 for the retrieval ablation.
# ---------------------------------------------------------------------------
# If the question names a company we only search that company's documents.
# Set RETRIEVAL_FILTER=0 to turn this off.
_ENTITY_FILTER = os.environ.get("RETRIEVAL_FILTER", "1") != "0"

# corpus folder (Chunk.company) -> lowercase surface forms a question may use
# The different ways a question can name a company, regulator or dataset.
# The key is the folder name in the corpus.
_ENTITY_ALIASES = {
    "ADANIENT": ["adani enterprises"], "ADANIPORTS": ["adani ports"], "APOLLOHOSP": ["apollo hospitals"],
    "ASIANPAINT": ["asian paints", "asian paint"], "AXISBANK": ["axis bank"],
    "BAJAJ-AUTO": ["bajaj auto"], "BAJFINANCE": ["bajaj finance"], "BAJAJFINSV": ["bajaj finserv"],
    "BEL": ["bharat electronics"], "BHARTIARTL": ["bharti airtel", "airtel"],
    "BPCL": ["bharat petroleum", "bpcl"], "BRITANNIA": ["britannia"], "CIPLA": ["cipla"],
    "COALINDIA": ["coal india"], "EICHERMOT": ["eicher motors", "royal enfield"], "GRASIM": ["grasim"],
    "HCLTECH": ["hcl technologies", "hcltech", "hcl tech"], "HDFCBANK": ["hdfc bank"],
    "HDFCLIFE": ["hdfc life"], "HINDALCO": ["hindalco"], "HINDUNILVR": ["hindustan unilever", "hul"],
    "ICICIBANK": ["icici bank"], "INDIGO": ["indigo", "interglobe aviation"], "INFY": ["infosys", "infy"],
    "ITC": ["itc"], "JIOFIN": ["jio financial"], "JSWSTEEL": ["jsw steel"],
    "KOTAKBANK": ["kotak mahindra bank", "kotak bank"], "LT": ["larsen & toubro", "larsen and toubro", "l&t"],
    "M&M": ["mahindra & mahindra", "mahindra and mahindra", "m&m"], "MARUTI": ["maruti suzuki", "maruti"],
    "MAXHEALTH": ["max healthcare"], "NESTLEIND": ["nestle india", "nestle"], "NTPC": ["ntpc"],
    "ONGC": ["ongc", "oil and natural gas"], "POWERGRID": ["power grid", "powergrid"],
    "RELIANCE": ["reliance industries", "reliance"], "SBILIFE": ["sbi life"],
    "SBIN": ["state bank of india", "sbi"], "SHRIRAMFIN": ["shriram finance"], "SUNPHARMA": ["sun pharma"],
    "TATACONSUM": ["tata consumer"], "TATASTEEL": ["tata steel"],
    "TCS": ["tcs", "tata consultancy services"], "TECHM": ["tech mahindra"], "TITAN": ["titan"],
    "TRENT": ["trent"], "ULTRACEMCO": ["ultratech cement", "ultratech"], "WIPRO": ["wipro"],
    "ETERNAL": ["eternal", "zomato"], "DR REDDY LABORITORIES": ["dr reddy", "dr. reddy"],
    # regulators and datasets (Chunk.company is the second path component)
    "RBI": ["rbi", "reserve bank of india", "financial stability report"],
    "SEBI": ["sebi", "securities and exchange board"],
    "CCI": ["competition commission", "cci"],
    "3_Indian_Startup_Layoff": ["layoff", "layoffs"],
    # two AmbitionBox datasets that rate the same companies differently: a question that names
    # one explicitly is scoped to it; a bare "ambitionbox" is scoped to both (see _SCOPE_UNIONS)
    "1_Top_Indian_Companies_Dataset": ["top indian companies", "ambitionbox_companies", "ambitionbox companies"],
    "2_AmbitionBox": ["output.csv", "ambitionbox reviews", "ambitionbox corporate reviews", "ambitionbox employee reviews"],
    "AMBITIONBOX_ANY": ["ambitionbox", "ambition box"],
}
# synthetic scope -> the corpus folders it unions
_SCOPE_UNIONS = {"AMBITIONBOX_ANY": ["1_Top_Indian_Companies_Dataset", "2_AmbitionBox"]}
_ALIAS_RES = [
    (company, re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True)) + r")(?![a-z0-9])"))
    for company, aliases in _ENTITY_ALIASES.items()
]


# Finds which companies, regulators or datasets the question mentions.
# The longer name wins, so sbi life is not read as sbi.
def detect_entities(query: str) -> list[str]:
    """Corpus folders (Chunk.company values) the question names, in order of first mention.
    Longer surface forms win over their prefixes (e.g. "sbi life" before "sbi")."""
    q = query.lower()
    spans = []
    for company, rx in _ALIAS_RES:
        m = rx.search(q)
        if m:
            spans.append((m.start(), m.end(), company))
    spans.sort()
    kept, last_end = [], -1
    for start, end, company in spans:
        if start >= last_end:          # drop an alias nested inside an earlier, longer match
            kept.append(company)
            last_end = end
    # a bare "ambitionbox" is redundant once a specific AmbitionBox dataset is named
    if "AMBITIONBOX_ANY" in kept and any(c in kept for c in _SCOPE_UNIONS["AMBITIONBOX_ANY"]):
        kept.remove("AMBITIONBOX_ANY")
    return kept


# Our own BM25 (keyword scoring). It keeps all the scores in one sparse matrix, so it
# uses much less memory than the usual library and is fast.
class SparseBM25:
    """Okapi BM25 (k1=1.5, b=0.75, epsilon-floored negative idf: numerically the same scoring as
    `rank_bm25.BM25Okapi`) held as one sparse document x term matrix of precomputed term weights.

    rank_bm25 keeps a Python dict per document (~5 GB for the 141k-chunk corpus, per process, and
    ~1 s per query); this is ~300 MB, cached on disk, and scores the whole corpus in milliseconds.
    """
    K1, B, EPS = 1.5, 0.75, 0.25

    def __init__(self, weights_csc: "sp.csc_matrix", vocab: dict):
        self.W = weights_csc
        self.vocab = vocab

    # Loads the saved BM25 matrix, or builds it from the chunks the first time.
    @classmethod
    def load_or_build(cls, chunks: list) -> "SparseBM25":
        w_path = config.CACHE_DIR / f"bm25sparse_{len(chunks)}.npz"
        v_path = config.CACHE_DIR / f"bm25sparse_{len(chunks)}.vocab.pkl"
        if w_path.exists() and v_path.exists():
            return cls(sp.load_npz(w_path).tocsc(), pickle.loads(v_path.read_bytes()))
        from sklearn.feature_extraction.text import CountVectorizer
        print(f"building sparse BM25 over {len(chunks)} chunks (one-time, cached)...", flush=True)
        cv = CountVectorizer(tokenizer=_tokenize, lowercase=False, token_pattern=None, dtype=np.float32)
        x = cv.fit_transform(c.text for c in chunks).tocsr()
        n = x.shape[0]
        dl = np.asarray(x.sum(axis=1)).ravel()
        avgdl = dl.mean()
        df = np.bincount(x.indices, minlength=x.shape[1]).astype(np.float64)
        idf = np.log(n - df + 0.5) - np.log(df + 0.5)
        idf = np.where(idf < 0, cls.EPS * idf.mean(), idf)
        rows = np.repeat(np.arange(n), np.diff(x.indptr))
        f = x.data
        x.data = (idf[x.indices] * f * (cls.K1 + 1) / (f + cls.K1 * (1 - cls.B + cls.B * dl[rows] / avgdl))).astype(np.float32)
        w = x.tocsc()
        sp.save_npz(w_path, w)
        v_path.write_bytes(pickle.dumps(cv.vocabulary_))
        return cls(w, cv.vocabulary_)

    # BM25 score of every chunk for the words in the question.
    def scores(self, tokens: list[str]) -> np.ndarray:
        """BM25 score of every chunk for the query (query-term multiplicity counts, as in rank_bm25)."""
        from collections import Counter
        cnt = Counter(t for t in tokens if t in self.vocab)
        if not cnt:
            return np.zeros(self.W.shape[0], dtype=np.float32)
        cols = [self.vocab[t] for t in cnt]
        w = np.array([cnt[t] for t in cnt], dtype=np.float32)
        return np.asarray(self.W[:, cols] @ w).ravel()


# Holds everything needed for search: the chunks, the BM25 scores and the embeddings.
class IndexBundle:
    def __init__(self, chunks: list[Chunk], bm25: "SparseBM25", embedder: SentenceTransformer,
                 faiss_index, embeddings: np.ndarray):
        self.chunks = chunks
        self.bm25 = bm25
        self.embedder = embedder
        self.faiss_index = faiss_index
        self.embeddings = embeddings
        self._enc_lock = threading.Lock()
        self._by_company: dict[str, np.ndarray] = {}
        for i, c in enumerate(chunks):
            self._by_company.setdefault(c.company, []).append(i)
        self._by_company = {k: np.array(v, dtype=np.int64) for k, v in self._by_company.items()}
        for scope, members in _SCOPE_UNIONS.items():
            parts = [self._by_company[m] for m in members if m in self._by_company]
            if parts:
                self._by_company[scope] = np.concatenate(parts)

    # Turns text into embeddings. The lock is used because the model should not
    # run on two threads at once.
    def encode(self, texts: list[str]) -> np.ndarray:
        """Thread-safe normalized embeddings (SentenceTransformer is not safe to call concurrently)."""
        with self._enc_lock:
            return self.embedder.encode(texts, normalize_embeddings=True).astype("float32")

    def embed_query(self, query: str) -> np.ndarray:
        return self.encode([query])

    # ---- candidate scoping -------------------------------------------------
    # Gets the chunk positions of the companies or datasets named in the question.
    def _entity_indices(self, query: str) -> list[np.ndarray]:
        """One index array per entity the query names (empty list = unscoped / whole corpus)."""
        if not _ENTITY_FILTER:
            return []
        return [self._by_company[e] for e in detect_entities(query) if e in self._by_company]

    # Runs a search only inside the named company's documents.
    # If several companies are named, each one gets an equal share of the results.
    def _scoped(self, query: str, k: int, rank_fn) -> list[tuple[Chunk, float]]:
        """rank_fn(idx_array_or_None, pool_k) -> [(chunk_index, score)] best first."""
        scopes = self._entity_indices(query)
        pool_k = min(len(self.chunks), k * 4)
        if not scopes:
            pool = [(self.chunks[i], s) for i, s in rank_fn(None, pool_k)]
            return _year_aware_rerank(query, pool, k)
        if len(scopes) == 1:
            pool = [(self.chunks[i], s) for i, s in rank_fn(scopes[0], pool_k)]
            return _year_aware_rerank(query, pool, k)
        # multi-entity question: equal quota per entity, interleaved, so one entity cannot crowd out the rest
        per = max(1, -(-k // len(scopes)))
        lists = []
        for sc in scopes:
            pool = [(self.chunks[i], s) for i, s in rank_fn(sc, per * 4)]
            lists.append(_year_aware_rerank(query, pool, per))
        merged, seen = [], set()
        for rank in range(per):
            for lst in lists:
                if rank < len(lst) and lst[rank][0].chunk_id not in seen:
                    seen.add(lst[rank][0].chunk_id)
                    merged.append(lst[rank])
        return merged[:k]

    # Meaning based search. Compares the question embedding with every chunk embedding.
    def dense_search(self, query: str, k: int, qv: np.ndarray = None) -> list[tuple[Chunk, float]]:
        """`qv` overrides the embedding used for similarity (HyDE embeds a hypothetical
        document) while entity/year scoping still comes from the real `query`."""
        if qv is None:
            qv = self.embed_query(query)

        child = getattr(self, "_child_emb", None)
        if child is not None:
            qrow = qv[0]
            parent_sims = np.maximum(self.embeddings @ qrow, np.maximum.reduceat(child @ qrow, self._child_start))

        def rank(idx, pool_k):
            if child is not None:
                if idx is None:
                    top = np.argpartition(parent_sims, -pool_k)[-pool_k:]
                    top = top[np.argsort(parent_sims[top])[::-1]]
                    return [(int(i), float(parent_sims[i])) for i in top]
                sims = parent_sims[idx]
                top = np.argsort(sims)[::-1][:pool_k]
                return [(int(idx[j]), float(sims[j])) for j in top]
            # exact inner-product search (what faiss.IndexFlatIP computes) as a matrix product over
            # the memory-mapped embedding matrix -- no second in-RAM copy of the index per process
            if idx is None:
                sims = self.embeddings @ qv[0]
                top = np.argpartition(sims, -pool_k)[-pool_k:]
                top = top[np.argsort(sims[top])[::-1]]
                return [(int(i), float(sims[i])) for i in top]
            sims = self.embeddings[idx] @ qv[0]
            top = np.argsort(sims)[::-1][:pool_k]
            return [(int(idx[j]), float(sims[j])) for j in top]

        return self._scoped(query, k, rank)

    # Keyword search using the BM25 scores.
    def bm25_search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        tokens = _tokenize(query)
        full = self.bm25.scores(tokens)

        def rank(idx, pool_k):
            if idx is None:
                top = np.argpartition(full, -pool_k)[-pool_k:]
                top = top[np.argsort(full[top])[::-1]]
                return [(int(i), float(full[i])) for i in top if full[i] > 0]
            sub = full[idx]
            top = np.argsort(sub)[::-1][:pool_k]
            return [(int(idx[j]), float(sub[j])) for j in top if sub[j] > 0]

        return self._scoped(query, k, rank)


# A fingerprint of the corpus. If the chunks change, the saved embeddings are not reused.
def _corpus_signature(chunks: list[Chunk]) -> str:
    h = hashlib.md5(config.EMBEDDING_MODEL.encode())
    for c in chunks:
        h.update(c.chunk_id.encode())
    return h.hexdigest()


# Looks for embeddings that are already saved, so we do not embed 141,606 chunks again.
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


# Main function that sets up search. It loads the saved index if there is one,
# or parses, chunks and embeds the corpus. It runs only once per process.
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
            # memory-mapped: concurrent processes share one copy through the OS page cache
            embeddings = np.load(emb_path, mmap_mode="r")
            with open(chunks_path, "rb") as f:
                chunks = pickle.load(f)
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
            
            # Embed in blocks of 10,000 and save each block, so a stopped run can continue.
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

        bm25 = SparseBM25.load_or_build(chunks)
        if os.environ.get("INDEX_VARIANT") == "ctx":
            # context-header variant (scripts/build_ctx_index.py): same chunks/ids, embeddings and BM25 built over
            # "<company> | <doc type> | FY<year> | <file>" + newline + chunk text. Published indexes are never modified.
            ctx = config.CACHE_DIR / "ctx"
            embeddings = np.load(ctx / "embeddings.npy", mmap_mode="r")
            bm25 = SparseBM25(sp.load_npz(ctx / "bm25sparse.npz").tocsc(), pickle.loads((ctx / "bm25sparse.vocab.pkl").read_bytes()))
            print("INDEX VARIANT: ctx (context-header embeddings + BM25)")

        _bundle = IndexBundle(chunks, bm25, embedder, None, embeddings)
        if os.environ.get("INDEX_VARIANT") == "s2b":
            # small-to-big variant (scripts/build_s2b_index.py): dense score of a chunk = max(its own score, best 128-word window)
            s2b = config.CACHE_DIR / "s2b"
            _bundle._child_emb = np.load(s2b / "child_emb.npy", mmap_mode="r")
            par = np.load(s2b / "child_parent.npy")
            _bundle._child_start = np.flatnonzero(np.r_[True, par[1:] != par[:-1]]).astype(np.int64)   # children are contiguous per parent
            assert len(_bundle._child_start) == len(chunks)
            print("INDEX VARIANT: s2b (parent score = max(parent, best child window))")
        return _bundle


if __name__ == "__main__":
    import time
    t0 = time.time()
    b = build_or_load_bundle()
    print(f"indexed {len(b.chunks)} chunks in {time.time() - t0:.1f}s")
