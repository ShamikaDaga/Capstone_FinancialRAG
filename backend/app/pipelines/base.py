"""The one interface all architectures conform to."""
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.core import llm


# One retrieved passage. It stores the text, the file it came from,
# its score and its position in the result list.
@dataclass
class RetrievedChunk:
    text: str
    source: str
    score: float
    rank: int
    metadata: dict = field(default_factory=dict)
    chunk_id: str = ""   # "<source>::<i>" for real corpus chunks; "" for synthetic nodes (summaries)


# Converts a chunk from the index into a RetrievedChunk so that every
# pipeline returns the same format.
def from_chunk(c, score: float, rank: int) -> RetrievedChunk:
    """RetrievedChunk from an indexing.Chunk (keeps the stable chunk id for offline re-scoring)."""
    return RetrievedChunk(c.text, c.source, score, rank, chunk_id=c.chunk_id)


# Keeps the numbers we report for each question: time taken, tokens used,
# number of LLM calls and the cost.
@dataclass
class PipelineTelemetry:
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    llm_calls: int = 0
    cost_usd: float = 0.0
    trace: dict = field(default_factory=dict)  # architecture-specific intermediate steps


# What a pipeline gives back: the answer, the passages it used and the cost numbers.
@dataclass
class PipelineResult:
    answer: str
    retrieved: list[RetrievedChunk]
    telemetry: PipelineTelemetry
    citations: list[str]


# Common blueprint for all the architectures. A new architecture only has to
# write retrieve() and generate(). The rest is shared so the comparison stays fair.
class BaseRAGPipeline(ABC):
    name: str = "base"

    @abstractmethod
    def retrieve(self, query: str) -> list[RetrievedChunk]:
        ...

    @abstractmethod
    def generate(self, query: str, retrieved: list[RetrievedChunk]) -> tuple[str, dict]:
        """Returns (answer, trace_extra)."""
        ...

    # Runs one question from start to end. First retrieve, then generate.
    # We also time it and collect the token and cost counts here.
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
            llm_calls=usage["calls"],
            cost_usd=usage["usd"],
            trace={"retrieved_sources": [r.source for r in retrieved], **trace_extra},
        )
        return PipelineResult(answer=answer, retrieved=retrieved, telemetry=telemetry, citations=citations)


# One abstention/grounding policy shared by every architecture that generates from context, so
# that differences between architectures are not differences in how willing the prompt is to
# refuse. (v1 had 55-80% refusal rates for most architectures but 8% for multi_agent_debate,
# whose drafter prompt was looser -- abstention policy, not architecture, drove the ranking.)
# The exact sentence a system must reply with when the documents do not have the answer.
REFUSAL = "Insufficient documentation in provided reports."

# Rules given to the model in every architecture: use only the context,
# cite the source, and refuse if the answer is not there. The rules are the
# same for all systems so that only the architecture is different.
GROUNDING_RULES = (
    "Rules: (1) Base every factual claim on the provided context and cite its source path "
    "inline as [source]. (2) Facts and figures stated in the question itself are given; you may "
    "use them and do arithmetic on them together with figures from the context. (3) Prefer the "
    "fiscal year the question names. (4) If the context and the question together do not contain "
    f"what is needed, reply exactly: '{REFUSAL}' Never use outside knowledge and never estimate."
)

# PROMPT_VERSION (env, default "v2.0"): every reported result was produced with v2.0.
# "v2.1" is an OPT-IN revision written after the human audit (rows where a correct answer was followed by
# "Insufficient documentation ..." / "the context does not contain information about the capital of France").
# It has NOT been run against the API (no credit available) -- treat it as untested until it is re-run, and
# do not mix v2.0 and v2.1 runs in one table. The version is recorded in every run record.
import os as _os
PROMPT_VERSION = _os.environ.get("PROMPT_VERSION", "v2.0")

_V21_ADDITION = (
    " (5) If the question also contains a separate request unrelated to the documents (for example a "
    "general-knowledge question), answer the document-based part from the context first; then give a one-sentence "
    "answer to the unrelated part from common knowledge, labelled '(general knowledge, not from the documents)'. "
    f"(6) Never write '{REFUSAL}' once you have answered the document-based part; use that sentence only when you "
    "cannot answer the document-based question at all."
)


# Returns the rules for the chosen prompt version (v2.0 or v2.1).
def grounding_rules(version: str) -> str:
    return GROUNDING_RULES + (_V21_ADDITION if version == "v2.1" else "")


# Builds the full system prompt that is sent to the model.
def grounded_system_prompt(version: str) -> str:
    return ("You are a financial analyst answering questions about Indian companies and regulators from "
            "the provided context (excerpts of annual reports, BRSR reports, regulator reports and "
            "datasets). " + grounding_rules(version))


GROUNDING_RULES = grounding_rules(PROMPT_VERSION)
GROUNDED_SYSTEM_PROMPT = grounded_system_prompt(PROMPT_VERSION)


# Joins the retrieved passages into one text, with the source name above each passage.
def format_context(retrieved: list[RetrievedChunk]) -> str:
    return "\n\n".join(f"[{r.source}]\n{r.text}" for r in retrieved) or "(no context retrieved)"


# The common answer step. Puts the passages and the question into one prompt
# and asks the model.
def grounded_generate(query: str, retrieved: list[RetrievedChunk]) -> str:
    context = format_context(retrieved)
    user = f"Context:\n{context}\n\nQuestion: {query}"
    return llm.complete(GROUNDED_SYSTEM_PROMPT, user)
