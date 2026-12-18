from app.pipelines.agentic import MultiAgentDebatePipeline, ProgramOfThoughtPipeline
from app.pipelines.baselines import (
    BM25K16Pipeline, BM25Pipeline, ClosedBookPipeline, DensePipeline, HybridLLMRerankPipeline,
    HybridRerankK16Pipeline, HybridRerankPipeline,
)
from app.pipelines.corrective import (
    AdaptiveRAGNoSkipPipeline, AdaptiveRAGPipeline, CRAGPipeline, SelfRAGPipeline,
)
from app.pipelines.structural import (
    GraphRAGPipeline, GraphRAGScopedPipeline, HyDEPipeline, RaptorLeafPrefPipeline, RaptorPipeline,
)

# The 11 architectures under study.
PIPELINES = {
    "bm25": BM25Pipeline,
    "dense": DensePipeline,
    "hybrid_rerank": HybridRerankPipeline,
    "hyde": HyDEPipeline,
    "raptor": RaptorPipeline,
    "graphrag": GraphRAGPipeline,
    "crag": CRAGPipeline,
    "self_rag": SelfRAGPipeline,
    "adaptive_rag": AdaptiveRAGPipeline,
    "multi_agent_debate": MultiAgentDebatePipeline,
    "program_of_thought": ProgramOfThoughtPipeline,
}

# Controls that put the 11 in context (not architectures under study).
CONTROLS = {
    "closed_book": ClosedBookPipeline,               # bare LLM, no retrieval
    "adaptive_rag_noskip": AdaptiveRAGNoSkipPipeline,  # Adaptive-RAG without its no-retrieval route
}

# Fixed-variant systems added after the human audit (task C). Never replace the originals; reported beside them.
VARIANTS = {
    "graphrag_scoped": GraphRAGScopedPipeline,   # graphrag honouring a named dataset/regulator scope
    "raptor_leafpref": RaptorLeafPrefPipeline,   # raptor with leaves only inside tabular sources
    "bm25_k16": BM25K16Pipeline,                 # bm25 giving the generator 16 passages instead of 8
    "hybrid_rerank_k16": HybridRerankK16Pipeline,  # hybrid_rerank keeping the top 16 instead of 8
    "hybrid_llmrerank": HybridLLMRerankPipeline,   # hybrid pool + one LLM re-ranking call, top 8 to the generator
}

# All 18 systems in one place so the API can find any of them by name.
ALL_PIPELINES = {**PIPELINES, **CONTROLS, **VARIANTS}


# Creates a pipeline from its name, for example hybrid_rerank.
def get_pipeline(name: str):
    return ALL_PIPELINES[name]()
