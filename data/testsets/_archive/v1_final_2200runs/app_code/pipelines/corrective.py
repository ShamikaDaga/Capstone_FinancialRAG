"""Tier 3: adaptive and self-correcting pipelines (CRAG, Self-RAG, Adaptive-RAG)."""
from app.core import config, llm
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import (
    BaseRAGPipeline, RetrievedChunk, GROUNDED_SYSTEM_PROMPT, format_context, grounded_generate,
)

# ----------------------------------------------------------------- CRAG ----

CRAG_EVAL_SYSTEM = (
    'Score how relevant this excerpt is to the question, 0.0 (irrelevant) to 1.0 (directly '
    'answers it). Respond as JSON: {"score": <float>}.'
)
QUERY_REFINE_SYSTEM = (
    "The retrieved context was a poor match for this question. Rewrite the question as a "
    "more specific search query likely to retrieve the right passage from an Indian "
    "corporate/regulatory document corpus. Respond with only the rewritten query."
)
RELEVANCE_THRESHOLD = 0.5


class CRAGPipeline(BaseRAGPipeline):
    name = "crag"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        scored = [(c, s, self._score_relevance(query, c.text)) for c, s in hits]
        avg_conf = sum(sc for *_, sc in scored) / len(scored) if scored else 0.0

        refined_query = None
        if avg_conf < RELEVANCE_THRESHOLD:
            refined_query = llm.complete(QUERY_REFINE_SYSTEM, query, max_tokens=100)
            hits2 = bundle.dense_search(refined_query, config.TOP_K)
            scored = [(c, s, self._score_relevance(query, c.text)) for c, s in hits2]

        kept = [(c, s, conf) for c, s, conf in scored if conf >= RELEVANCE_THRESHOLD] or scored
        self._trigger = {"avg_confidence": avg_conf, "refined_query": refined_query, "stripped": len(scored) - len(kept)}
        return [RetrievedChunk(c.text, c.source, conf, r + 1) for r, (c, s, conf) in enumerate(kept)]

    @staticmethod
    def _score_relevance(query: str, text: str) -> float:
        try:
            result = llm.complete_json(CRAG_EVAL_SYSTEM, f"Question: {query}\n\nExcerpt: {text[:1000]}", max_tokens=50)
            return float(result.get("score", 0.0))
        except Exception:
            return 0.5

    def generate(self, query, retrieved):
        answer = grounded_generate(query, retrieved)
        return answer, {"crag_corrective_trigger": getattr(self, "_trigger", {})}


# -------------------------------------------------------------- Self-RAG ---

ISREL_SYSTEM = 'Is this excerpt relevant to the question? Respond JSON: {"is_relevant": true/false}.'
ISSUP_SYSTEM = (
    'Is every factual claim in this answer directly supported by the given context? '
    'Respond JSON: {"is_supported": true/false}.'
)
ISUSE_SYSTEM = 'Does this answer actually address what was asked, usefully? Respond JSON: {"is_useful": true/false}.'


class SelfRAGPipeline(BaseRAGPipeline):
    name = "self_rag"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K * 2)
        reflection = []
        kept = []
        for c, s in hits:
            try:
                is_rel = llm.complete_json(ISREL_SYSTEM, f"Question: {query}\nExcerpt: {c.text[:800]}", max_tokens=30)["is_relevant"]
            except Exception:
                is_rel = True
            reflection.append({"source": c.source, "IsRel": is_rel})
            if is_rel:
                kept.append((c, s))
        self._reflection = reflection
        kept = kept[: config.TOP_K] or hits[: config.TOP_K]
        return [RetrievedChunk(c.text, c.source, s, r + 1) for r, (c, s) in enumerate(kept)]

    def generate(self, query, retrieved):
        answer = grounded_generate(query, retrieved)
        context = format_context(retrieved)
        try:
            is_sup = llm.complete_json(ISSUP_SYSTEM, f"Context: {context}\nAnswer: {answer}", max_tokens=30)["is_supported"]
        except Exception:
            is_sup = True
        try:
            is_use = llm.complete_json(ISUSE_SYSTEM, f"Question: {query}\nAnswer: {answer}", max_tokens=30)["is_useful"]
        except Exception:
            is_use = True
        if not is_sup:
            answer = "Insufficient documentation in provided reports."
        trace = {"self_rag_reflection": getattr(self, "_reflection", []), "IsSup": is_sup, "IsUse": is_use}
        return answer, trace


# ----------------------------------------------------------- Adaptive-RAG ---

CLASSIFY_SYSTEM = (
    'Classify this question\'s retrieval need. "direct": general knowledge, no document lookup '
    'needed. "single_hop": answerable from one passage of a financial/regulatory document. '
    '"multi_hop": requires combining facts from multiple documents or reasoning steps. '
    'Respond JSON: {"route": "direct"|"single_hop"|"multi_hop"}.'
)
DECOMPOSE_SYSTEM = (
    'Break this multi-hop financial question into 2-4 self-contained sub-questions, each '
    'answerable independently from a single document. Respond JSON: {"sub_questions": [...]}.'
)


class AdaptiveRAGPipeline(BaseRAGPipeline):
    name = "adaptive_rag"

    def retrieve(self, query):
        try:
            route = llm.complete_json(CLASSIFY_SYSTEM, query, max_tokens=30).get("route", "single_hop")
        except Exception:
            route = "single_hop"
        self._route = route
        bundle = build_or_load_bundle()

        if route == "direct":
            return []
        if route == "single_hop":
            hits = bundle.dense_search(query, config.TOP_K)
            return [RetrievedChunk(c.text, c.source, s, r + 1) for r, (c, s) in enumerate(hits)]

        # multi_hop
        try:
            sub_qs = llm.complete_json(DECOMPOSE_SYSTEM, query, max_tokens=300).get("sub_questions", [query])
        except Exception:
            sub_qs = [query]
        self._sub_questions = sub_qs
        retrieved, seen = [], set()
        for sq in sub_qs:
            for c, s in bundle.dense_search(sq, max(1, config.TOP_K // len(sub_qs) or 1)):
                if c.chunk_id not in seen:
                    seen.add(c.chunk_id)
                    retrieved.append(RetrievedChunk(c.text, c.source, s, len(retrieved) + 1))
        return retrieved[: config.TOP_K]

    def generate(self, query, retrieved):
        if self._route == "direct":
            answer = llm.complete(
                "Answer briefly and factually from general knowledge; this question needs no document lookup.",
                query,
            )
        else:
            answer = grounded_generate(query, retrieved)
        trace = {"adaptive_route": self._route, "sub_questions": getattr(self, "_sub_questions", None)}
        return answer, trace
