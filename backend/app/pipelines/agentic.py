"""Tier 4: agentic and programmatic workflows (Multi-Agent Debate, Program-of-Thought)."""
import json

from app.core import config, llm
from app.core.sandbox import SandboxError, run_pot_script
from app.indexing.stores import build_or_load_bundle
from app.pipelines.base import (
    BaseRAGPipeline, GROUNDING_RULES, REFUSAL, RetrievedChunk, format_context, from_chunk,
)

# ------------------------------------------------------- Multi-Agent Debate

# Same grounding/abstention rules as every other architecture (GROUNDING_RULES): the debate
# structure, not a looser refusal policy, is what is being measured.
DRAFTER_SYSTEM = (
    "You are Agent A, a financial analyst. Draft an answer from the given context. " + GROUNDING_RULES
)
AUDITOR_SYSTEM = (
    "You are Agent B, a financial auditor. Check the draft answer against the context and the "
    "question for: (1) mathematical consistency of any figures/ratios, (2) whether every claim "
    "has a valid citation to a source actually present in the context. List concrete problems "
    "found, or say 'No issues found.' if none."
)
JUDGE_SYSTEM = (
    "You are Agent C, the presiding judge. Given the draft answer and the auditor's critique, "
    "produce the final, corrected answer. If the auditor found unsupported or inconsistent "
    "claims, remove or fix them. Keep citations. Facts and figures stated in the question itself "
    "are given. If nothing verifiable remains, respond "
    f"exactly: '{REFUSAL}'"
)


# Debate. Three LLM roles. Agent A writes a draft, Agent B checks it and
# Agent C gives the final answer. That is 3 LLM calls for each question.
class MultiAgentDebatePipeline(BaseRAGPipeline):
    name = "multi_agent_debate"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [from_chunk(c, s, r + 1) for r, (c, s) in enumerate(hits)]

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
    "From this context and the question, extract every clearly-stated numeric line item relevant "
    "to the question (including figures stated in the question itself) as a flat JSON object of "
    "{label: number}. Use the exact figures present; do not estimate or invent values. Respond "
    'JSON: {"data": {...}, "note": "<any caveat>"}.'
)
CODE_SYSTEM = (
    "Write a short pandas/numpy script (no imports needed, pd/np/df are already available) "
    "that computes the answer to the question using only the variable `df` (a one-row "
    "DataFrame of the extracted figures). Print the final result as: print(f'RESULT: {value}'). "
    "No file, network, or OS access. Respond with ONLY the Python code, no markdown fences."
)


# Program of Thought. The LLM takes the numbers out of the passages and then writes
# a small program to do the calculation. The program runs in a sandbox.
class ProgramOfThoughtPipeline(BaseRAGPipeline):
    name = "program_of_thought"

    def retrieve(self, query):
        bundle = build_or_load_bundle()
        hits = bundle.dense_search(query, config.TOP_K)
        return [from_chunk(c, s, r + 1) for r, (c, s) in enumerate(hits)]

    def generate(self, query, retrieved):
        context = format_context(retrieved)
        extraction_failed = False
        try:
            extracted = llm.complete_json(EXTRACT_SYSTEM, f"Context:\n{context}\n\nQuestion: {query}", max_tokens=500)
        except llm.PARSE_FALLBACK_ERRORS:        # unparseable output only; API errors propagate (recorded, retried)
            extracted = {"data": {}, "note": "extraction failed"}
            extraction_failed = True
        data = extracted.get("data", {})

        if not data:
            return "Insufficient documentation in provided reports.", {
                "pot_extracted_data": data, "pot_code": None, "pot_extraction_failed": extraction_failed}

        # Ask the LLM to write the code for the calculation.
        code = llm.complete(CODE_SYSTEM, f"Question: {query}\nExtracted figures: {json.dumps(data)}", max_tokens=400)
        code = code.strip().strip("`")
        if code.lower().startswith("python"):
            code = code[6:]

        try:
            # Run the code in the sandbox and take the line that starts with RESULT.
            stdout = run_pot_script(code, json.dumps([data]))
            result_line = next((l for l in stdout.splitlines() if l.startswith("RESULT:")), stdout)
            answer = f"{result_line.replace('RESULT:', '').strip()} (source figures: {extracted.get('note', '')})"
            error = None
        except SandboxError as e:
            answer = "Insufficient documentation in provided reports."
            error = str(e)

        trace = {"pot_extracted_data": data, "pot_code": code, "pot_sandbox_error": error}
        return answer, trace
