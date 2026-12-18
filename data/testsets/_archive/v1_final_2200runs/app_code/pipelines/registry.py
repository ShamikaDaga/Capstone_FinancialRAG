from app.pipelines.agentic import MultiAgentDebatePipeline, ProgramOfThoughtPipeline
from app.pipelines.baselines import BM25Pipeline, DensePipeline, HybridRerankPipeline
from app.pipelines.corrective import AdaptiveRAGPipeline, CRAGPipeline, SelfRAGPipeline
from app.pipelines.structural import GraphRAGPipeline, HyDEPipeline, RaptorPipeline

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


def get_pipeline(name: str):
    return PIPELINES[name]()
