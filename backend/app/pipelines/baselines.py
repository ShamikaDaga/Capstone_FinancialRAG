import threading

from sentence_transformers import CrossEncoder

from app.core import config, llm
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import BaseRAGPipeline, RetrievedChunk, from_chunk, grounded_generate

# The cross-encoder is the model that re-scores passages. It is loaded only
# once because loading takes time.
_cross_encoder = None
_ce_lock = threading.RLock()   # re-entrant: _ce_predict holds it while _get_cross_encoder may take it


def _get_cross_encoder() -> CrossEncoder:
    global _cross_encoder
    if _cross_encoder is None:
        with _ce_lock:
            if _cross_encoder is None:
                _cross_encoder = CrossEncoder(config.CROSS_ENCODER_MODEL, max_length=512)
    return _cross_encoder


# Scores the question and passage pairs. The lock is there so that two
# threads do not use the model at the same time.
def _ce_predict(pairs):
    with _ce_lock:  # torch module is not safe to call from several threads at once
        return _get_cross_encoder().predict(pairs, batch_size=16)


# Keyword search. Finds passages that have the same words as the question.
class BM25Pipeline(BaseRAGPipeline):
    name = "bm25"
    top_k = None            # None = the shared TOP_K; the labelled "more context" variants override it

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.bm25_search(query, self.top_k or config.TOP_K)
        return [from_chunk(c, s, i + 1) for i, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}


# Meaning based search. Uses embeddings, so it can match passages with a
# similar meaning even if the exact words are different.
class DensePipeline(BaseRAGPipeline):
    name = "dense"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [from_chunk(c, s, i + 1) for i, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}


# Our best original system. Takes the top 32 from BM25 and from dense search,
# merges them, and then the cross-encoder keeps the best 8.
class HybridRerankPipeline(BaseRAGPipeline):
    """RRF fusion of BM25 + dense, then cross-encoder rerank to top-K."""
    name = "hybrid_rerank"
    top_k = None            # None = the shared TOP_K; the RRF pool stays 4 x the shared TOP_K (= 32) in every variant

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        pool_k = config.TOP_K * 4
        bm25_hits = bundle.bm25_search(query, pool_k)
        dense_hits = bundle.dense_search(query, pool_k)

        # Reciprocal rank fusion. A passage gets more points when it is ranked higher.
        # If it is in both lists it gets points from both.
        rrf_scores: dict[str, float] = {}
        chunk_by_id = {}
        for rank_list in (bm25_hits, dense_hits):
            for rank, (c, _) in enumerate(rank_list, start=1):
                rrf_scores[c.chunk_id] = rrf_scores.get(c.chunk_id, 0.0) + 1.0 / (config.RRF_K + rank)
                chunk_by_id[c.chunk_id] = c

        fused_ids = sorted(rrf_scores, key=rrf_scores.get, reverse=True)[: pool_k]
        candidates = [chunk_by_id[cid] for cid in fused_ids]
        if not candidates:
            return []

        # The cross-encoder reads the question and each passage together and
        # gives a score. We keep the highest scores.
        pairs = [[query, c.text] for c in candidates]
        ce_scores = _ce_predict(pairs)
        order = sorted(range(len(candidates)), key=lambda i: ce_scores[i], reverse=True)[: (self.top_k or config.TOP_K)]
        return [from_chunk(candidates[i], float(ce_scores[i]), rank + 1) for rank, i in enumerate(order)]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}


# Same as BM25 but gives 16 passages to the model instead of 8.
# Used to test if more context helps.
class BM25K16Pipeline(BM25Pipeline):
    """LABELLED VARIANT: bm25 handing 16 passages (not the shared 8) to the generator. Free retrieval study:
    scripts/hybrid_k_sweep.py and retrieval_variants.json (recall@16 vs @8). The published `bm25` is unchanged."""
    name = "bm25_k16"
    top_k = 16


# Same as the hybrid system but keeps 16 passages instead of 8.
class HybridRerankK16Pipeline(HybridRerankPipeline):
    """LABELLED VARIANT: hybrid_rerank (same RRF pool of 32, same cross-encoder) keeping the top 16 instead of 8."""
    name = "hybrid_rerank_k16"
    top_k = 16


# Model used only for the LLM re-ranking step. It is not the answer model.
RERANK_MODEL = "openai/gpt-oss-120b"     # reranker role (like the RAPTOR summariser role): not the generator, not the judge's family-mate of qwen
RERANK_SYSTEM = (
    "You select evidence passages for a financial question-answering system. Given a question and numbered passages from Indian company "
    "annual reports, BRSR reports, regulator reports or review datasets, return the numbers of the passages that most likely contain the exact "
    "figure or fact needed to answer the question (prefer the fiscal year and entity the question names; for dataset questions prefer the row "
    "of the named entity). Respond with ONLY JSON: {\"ranking\": [n1, n2, ...]} listing at most 16 passage numbers, best first."
)


# The variant that reached 85.5%. Takes 64 candidates from the hybrid search,
# asks one LLM call to pick the passages most likely to have the answer,
# and sends the top 8 to the answer model.
class HybridLLMRerankPipeline(HybridRerankPipeline):
    """LABELLED VARIANT. Same BM25 + dense RRF candidate pool and cross-encoder order as hybrid_rerank; then ONE extra LLM call (gpt-oss-120b,
    temperature 0) reads the numbered pool in cross-encoder order and returns the passages most likely to contain the answer. The first `top_k`
    of the LLM's picks (padded with cross-encoder order if it returns fewer / unparseable output) go to the generator, with the shared prompt.
    Motivation and offline evidence: scripts/retrieval_failure_analysis.py, scripts/llm_rerank_eval.py."""
    name = "hybrid_llmrerank"
    pool = 64          # chosen offline (scripts/llm_rerank_eval.py): evidence recall@8 .964 (pool 64) vs .904 (pool 32); top_k = shared TOP_K = 8
    top_k = None

    def retrieve(self, query):
        import json as _json, re as _re
        bundle = build_or_load_bundle()
        pool_k = self.pool
        sc, byid = {}, {}
        for lst in (bundle.bm25_search(query, pool_k), bundle.dense_search(query, pool_k)):
            for r, (c, _) in enumerate(lst, 1):
                sc[c.chunk_id] = sc.get(c.chunk_id, 0.0) + 1.0 / (config.RRF_K + r); byid[c.chunk_id] = c
        cands = [byid[i] for i in sorted(sc, key=sc.get, reverse=True)[:pool_k]]
        if not cands:
            return []
        ce = _ce_predict([[query, c.text] for c in cands])
        order = [cands[i] for i in sorted(range(len(cands)), key=lambda i: ce[i], reverse=True)]
        # Number the passages and send them to the LLM so it can rank them.
        user = f"Question: {query}\n\n" + "\n\n".join(f"[{i + 1}] ({c.source})\n{c.text}" for i, c in enumerate(order))
        k = self.top_k or config.TOP_K
        ids, fallback = [], False
        try:
            txt = llm.complete(RERANK_SYSTEM, user, max_tokens=300, model=RERANK_MODEL)
            ids = [int(x) for x in _json.loads(_re.search(r"\{.*\}", txt, _re.S).group(0))["ranking"] if 1 <= int(x) <= len(order)]
        except llm.PARSE_FALLBACK_ERRORS:        # unparseable ranking -> cross-encoder order (counted); API errors propagate
            fallback = True
        # Take the LLM's picks first and fill the rest in the cross-encoder order.
        # So even if the LLM reply is broken, the system still works.
        seen, picked = set(), []
        for i in ids:
            if i not in seen:
                seen.add(i); picked.append(order[i - 1])
        picked += [c for i, c in enumerate(order, 1) if i not in seen]
        self._rerank_trace = {"llm_rerank_requested": len(ids), "llm_rerank_parse_fallback": fallback or not ids, "pool": pool_k}
        return [from_chunk(c, 1.0 / (r + 1), r + 1) for r, c in enumerate(picked[:k])]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), getattr(self, "_rerank_trace", {})


CLOSED_BOOK_SYSTEM = (
    "Answer the question as accurately as you can from your own knowledge; no documents are "
    "provided. If you do not know or are not sure of the specific figure, say you do not know "
    "rather than guessing."
)


# Control. No documents at all, the model answers from its own memory.
# It shows how much retrieval really adds.
class ClosedBookPipeline(BaseRAGPipeline):
    """Control, not one of the 11 studied architectures: the bare LLM with no retrieval. It
    quantifies how much of the benchmark the model already knows (parametric knowledge /
    possible pre-training contamination) and so what retrieval actually adds."""
    name = "closed_book"

    def retrieve(self, query):
        return []

    def generate(self, query, retrieved):
        return llm.complete(CLOSED_BOOK_SYSTEM, query), {}
