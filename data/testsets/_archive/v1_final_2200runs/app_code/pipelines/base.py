"""The one interface all 11 architectures conform to."""
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.core import llm


@dataclass
class RetrievedChunk:
    text: str
    source: str
    score: float
    rank: int
    metadata: dict = field(default_factory=dict)


@dataclass
class PipelineTelemetry:
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    trace: dict = field(default_factory=dict)  # architecture-specific intermediate steps


@dataclass
class PipelineResult:
    answer: str
    retrieved: list[RetrievedChunk]
    telemetry: PipelineTelemetry
    citations: list[str]


class BaseRAGPipeline(ABC):
    name: str = "base"

    @abstractmethod
    def retrieve(self, query: str) -> list[RetrievedChunk]:
        ...

    @abstractmethod
    def generate(self, query: str, retrieved: list[RetrievedChunk]) -> tuple[str, dict]:
        """Returns (answer, trace_extra)."""
        ...

    def run(self, query: str) -> PipelineResult:
        llm.reset_usage()
        t0 = time.perf_counter()
        retrieved = self.retrieve(query)
        answer, trace_extra = self.generate(query, retrieved)
        latency = time.perf_counter() - t0
        usage = llm.get_usage()
        citations = sorted({r.source for r in retrieved})
        telemetry = PipelineTelemetry(
            latency_s=latency,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            trace={"retrieved_sources": [r.source for r in retrieved], **trace_extra},
        )
        return PipelineResult(answer=answer, retrieved=retrieved, telemetry=telemetry, citations=citations)


GROUNDED_SYSTEM_PROMPT = (
    "You are a financial analyst answering questions strictly from the provided Indian "
    "corporate/regulatory context. Cite the source path for every claim inline as [source]. "
    "If the context does not contain the answer, reply exactly: "
    "'Insufficient documentation in provided reports.' Never use outside knowledge or estimate."
)


def format_context(retrieved: list[RetrievedChunk]) -> str:
    return "\n\n".join(f"[{r.source}]\n{r.text}" for r in retrieved) or "(no context retrieved)"


def grounded_generate(query: str, retrieved: list[RetrievedChunk]) -> str:
    context = format_context(retrieved)
    user = f"Context:\n{context}\n\nQuestion: {query}"
    return llm.complete(GROUNDED_SYSTEM_PROMPT, user)
