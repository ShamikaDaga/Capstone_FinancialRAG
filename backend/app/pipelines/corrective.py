"""Tier 3: adaptive and self-correcting pipelines (CRAG, Self-RAG, Adaptive-RAG)."""
from app.core import config, llm
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import (
    BaseRAGPipeline, RetrievedChunk, GROUNDED_SYSTEM_PROMPT, format_context, from_chunk, grounded_generate,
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


# CRAG. The LLM scores how relevant each passage is. If the average is low,
# the question is rewritten and searched again, and weak passages are dropped.
class CRAGPipeline(BaseRAGPipeline):
    name = "crag"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        self._fallbacks = 0
        hits = bundle.dense_search(query, config.TOP_K)
        scored = [(c, s, self._score_relevance(query, c.text)) for c, s in hits]
        avg_conf = sum(sc for *_, sc in scored) / len(scored) if scored else 0.0

        refined_query = None
        if avg_conf < RELEVANCE_THRESHOLD:
            refined_query = llm.complete(QUERY_REFINE_SYSTEM, query, max_tokens=100)
            hits2 = bundle.dense_search(refined_query, config.TOP_K)
            scored = [(c, s, self._score_relevance(query, c.text)) for c, s in hits2]

        kept = [(c, s, conf) for c, s, conf in scored if conf >= RELEVANCE_THRESHOLD] or scored
        self._trigger = {"avg_confidence": avg_conf, "refined_query": refined_query, "stripped": len(scored) - len(kept),
                         "score_parse_fallbacks": self._fallbacks}
        return [from_chunk(c, conf, r + 1) for r, (c, s, conf) in enumerate(kept)]

    # Asks the LLM for a relevance score from 0 to 1.
    # If the reply cannot be read we use 0.5.
    def _score_relevance(self, query: str, text: str) -> float:
        try:
            result = llm.complete_json(CRAG_EVAL_SYSTEM, f"Question: {query}\n\nExcerpt: {text[:1000]}", max_tokens=50)
            return float(result.get("score", 0.0))
        except llm.PARSE_FALLBACK_ERRORS:        # unparseable score -> neutral 0.5 (counted); API errors propagate
            self._fallbacks += 1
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


# Self-RAG. Gets 16 passages and asks the LLM if each one is relevant, keeping the
# relevant ones. After the answer it checks if the answer is supported by the passages.
class SelfRAGPipeline(BaseRAGPipeline):
    name = "self_rag"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K * 2)
        reflection = []
        kept = []
        self._fallbacks = 0
        for c, s in hits:
            try:
                is_rel = llm.complete_json(ISREL_SYSTEM, f"Question: {query}\nExcerpt: {c.text[:800]}", max_tokens=30)["is_relevant"]
            except llm.PARSE_FALLBACK_ERRORS:     # unparseable verdict -> keep the passage (counted); API errors propagate
                is_rel = True
                self._fallbacks += 1
            reflection.append({"source": c.source, "IsRel": is_rel})
            if is_rel:
                kept.append((c, s))
        self._reflection = reflection
        kept = kept[: config.TOP_K] or hits[: config.TOP_K]
        return [from_chunk(c, s, r + 1) for r, (c, s) in enumerate(kept)]

    def generate(self, query, retrieved):
        answer = grounded_generate(query, retrieved)
        context = format_context(retrieved)
        try:
            is_sup = llm.complete_json(ISSUP_SYSTEM, f"Context: {context}\nAnswer: {answer}", max_tokens=30)["is_supported"]
        except llm.PARSE_FALLBACK_ERRORS:
            is_sup = True
            self._fallbacks = getattr(self, "_fallbacks", 0) + 1
        try:
            is_use = llm.complete_json(ISUSE_SYSTEM, f"Question: {query}\nAnswer: {answer}", max_tokens=30)["is_useful"]
        except llm.PARSE_FALLBACK_ERRORS:
            is_use = True
            self._fallbacks = getattr(self, "_fallbacks", 0) + 1
        # If the answer is not supported by the passages we replace it with the refusal sentence.
        if not is_sup:
            answer = "Insufficient documentation in provided reports."
        trace = {"self_rag_reflection": getattr(self, "_reflection", []), "IsSup": is_sup, "IsUse": is_use,
                 "verdict_parse_fallbacks": getattr(self, "_fallbacks", 0)}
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


# Adaptive-RAG. The LLM first decides how hard the question is. Direct means no search,
# single hop means one search, multi hop means split it into sub-questions.
class AdaptiveRAGPipeline(BaseRAGPipeline):
    name = "adaptive_rag"
    allow_direct = True    # the no-retrieval route of the original method

    def retrieve(self, query):
        try:
            route = llm.complete_json(CLASSIFY_SYSTEM, query, max_tokens=30).get("route", "single_hop")
        except llm.PARSE_FALLBACK_ERRORS:        # unparseable route -> single_hop; API errors propagate
            route = "single_hop"
        self._route = self._route_raw = route
        bundle = build_or_load_bundle()

        if route == "direct" and self.allow_direct:
            return []
        if route in ("single_hop", "direct"):     # "direct" only reaches here for the no-skip control
            self._route = "single_hop"
            hits = bundle.dense_search(query, config.TOP_K)
            return [from_chunk(c, s, r + 1) for r, (c, s) in enumerate(hits)]

        # multi_hop
        try:
            sub_qs = llm.complete_json(DECOMPOSE_SYSTEM, query, max_tokens=300).get("sub_questions", [query])
        except llm.PARSE_FALLBACK_ERRORS:
            sub_qs = [query]
        self._sub_questions = sub_qs
        retrieved, seen = [], set()
        for sq in sub_qs:
            for c, s in bundle.dense_search(sq, max(1, config.TOP_K // len(sub_qs) or 1)):
                if c.chunk_id not in seen:
                    seen.add(c.chunk_id)
                    retrieved.append(from_chunk(c, s, len(retrieved) + 1))
        return retrieved[: config.TOP_K]

    def generate(self, query, retrieved):
        if self._route == "direct":
            answer = llm.complete(
                "Answer briefly and factually from general knowledge; this question needs no document lookup.",
                query,
            )
        else:
            answer = grounded_generate(query, retrieved)
        trace = {"adaptive_route": self._route, "adaptive_route_raw": getattr(self, "_route_raw", self._route),
                 "sub_questions": getattr(self, "_sub_questions", None)}
        return answer, trace


# Control. Same as Adaptive-RAG but it is never allowed to skip the search.
class AdaptiveRAGNoSkipPipeline(AdaptiveRAGPipeline):
    """Control: Adaptive-RAG with the no-retrieval ("direct") route disabled -- questions the
    classifier would answer from parametric knowledge are retrieved-for instead. Isolates how
    much of Adaptive-RAG's score comes from routing between retrieval strategies versus from
    bypassing retrieval (and the grounded-only prompt) altogether."""
    name = "adaptive_rag_noskip"
    allow_direct = False
