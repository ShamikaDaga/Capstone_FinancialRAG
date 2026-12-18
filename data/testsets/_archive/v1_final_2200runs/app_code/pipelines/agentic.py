"""Tier 4: agentic and programmatic workflows (Multi-Agent Debate, Program-of-Thought)."""
import json

from app.core import config, llm
from app.core.sandbox import SandboxError, run_pot_script
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import BaseRAGPipeline, RetrievedChunk, format_context

# ------------------------------------------------------- Multi-Agent Debate

DRAFTER_SYSTEM = (
    "You are Agent A, a financial analyst. Draft an answer strictly from the given context, "
    "citing sources inline as [source]. If context is insufficient, say so plainly."
)
AUDITOR_SYSTEM = (
    "You are Agent B, a financial auditor. Check the draft answer against the context for: "
    "(1) mathematical consistency of any figures/ratios, (2) whether every claim has a valid "
    "citation to a source actually present in the context. List concrete problems found, or "
    "say 'No issues found.' if none."
)
JUDGE_SYSTEM = (
    "You are Agent C, the presiding judge. Given the draft answer and the auditor's critique, "
    "produce the final, corrected answer. If the auditor found unsupported or inconsistent "
    "claims, remove or fix them. Keep citations. If nothing verifiable remains, respond "
    "exactly: 'Insufficient documentation in provided reports.'"
)


class MultiAgentDebatePipeline(BaseRAGPipeline):
    name = "multi_agent_debate"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [RetrievedChunk(c.text, c.source, s, r + 1) for r, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        context = format_context(retrieved)
        draft = llm.complete(DRAFTER_SYSTEM, f"Context:\n{context}\n\nQuestion: {query}")
        critique = llm.complete(AUDITOR_SYSTEM, f"Context:\n{context}\n\nDraft answer:\n{draft}")
        verdict = llm.complete(
            JUDGE_SYSTEM,
            f"Context:\n{context}\n\nDraft answer:\n{draft}\n\nAuditor critique:\n{critique}",
        )
        trace = {"debate_rounds": [{"agent": "A_drafter", "output": draft},
                                     {"agent": "B_auditor", "output": critique},
                                     {"agent": "C_judge", "output": verdict}]}
        return verdict, trace


# ------------------------------------------------------- Program-of-Thought

EXTRACT_SYSTEM = (
    "From this context, extract every clearly-stated numeric line item relevant to the "
    "question as a flat JSON object of {label: number}. Use the exact figures present; do not "
    'estimate or invent values. Respond JSON: {"data": {...}, "note": "<any caveat>"}.'
)
CODE_SYSTEM = (
    "Write a short pandas/numpy script (no imports needed, pd/np/df are already available) "
    "that computes the answer to the question using only the variable `df` (a one-row "
    "DataFrame of the extracted figures). Print the final result as: print(f'RESULT: {value}'). "
    "No file, network, or OS access. Respond with ONLY the Python code, no markdown fences."
)


class ProgramOfThoughtPipeline(BaseRAGPipeline):
    name = "program_of_thought"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [RetrievedChunk(c.text, c.source, s, r + 1) for r, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        context = format_context(retrieved)
        try:
            extracted = llm.complete_json(EXTRACT_SYSTEM, f"Context:\n{context}\n\nQuestion: {query}", max_tokens=500)
        except Exception:
            extracted = {"data": {}, "note": "extraction failed"}
        data = extracted.get("data", {})

        if not data:
            return "Insufficient documentation in provided reports.", {"pot_extracted_data": data, "pot_code": None}

        code = llm.complete(CODE_SYSTEM, f"Question: {query}\nExtracted figures: {json.dumps(data)}", max_tokens=400)
        code = code.strip().strip("`")
        if code.lower().startswith("python"):
            code = code[6:]

        try:
            stdout = run_pot_script(code, json.dumps([data]))
            result_line = next((l for l in stdout.splitlines() if l.startswith("RESULT:")), stdout)
            answer = f"{result_line.replace('RESULT:', '').strip()} (source figures: {extracted.get('note', '')})"
            error = None
        except SandboxError as e:
            answer = "Insufficient documentation in provided reports."
            error = str(e)

        trace = {"pot_extracted_data": data, "pot_code": code, "pot_sandbox_error": error}
        return answer, trace
