from sentence_transformers import CrossEncoder

from app.core import config
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import BaseRAGPipeline, RetrievedChunk, grounded_generate

_cross_encoder = None


def _get_cross_encoder() -> CrossEncoder:
    global _cross_encoder
    if _cross_encoder is None:
        _cross_encoder = CrossEncoder(config.CROSS_ENCODER_MODEL)
    return _cross_encoder


class BM25Pipeline(BaseRAGPipeline):
    name = "bm25"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.bm25_search(query, config.TOP_K)
        return [RetrievedChunk(c.text, c.source, s, i + 1) for i, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}


class DensePipeline(BaseRAGPipeline):
    name = "dense"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [RetrievedChunk(c.text, c.source, s, i + 1) for i, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}


class HybridRerankPipeline(BaseRAGPipeline):
    """RRF fusion of BM25 + dense, then cross-encoder rerank to top-K."""
    name = "hybrid_rerank"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        pool_k = config.TOP_K * 4
        bm25_hits = bundle.bm25_search(query, pool_k)
        dense_hits = bundle.dense_search(query, pool_k)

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

        pairs = [[query, c.text] for c in candidates]
        ce_scores = _get_cross_encoder().predict(pairs)
        order = sorted(range(len(candidates)), key=lambda i: ce_scores[i], reverse=True)[: config.TOP_K]
        return [
            RetrievedChunk(candidates[i].text, candidates[i].source, float(ce_scores[i]), rank + 1)
            for rank, i in enumerate(order)
        ]

    def generate(self, query, retrieved):
        return grounded_generate(query, retrieved), {}
