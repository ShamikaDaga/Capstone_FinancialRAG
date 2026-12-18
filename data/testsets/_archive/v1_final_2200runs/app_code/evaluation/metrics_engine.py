"""All 13 metrics from Section 4, as deterministic functions.

Retrieval/efficiency metrics are pure arithmetic. The four "trustworthiness
+ accuracy" judgments (Answer Accuracy, Faithfulness, Answer Relevance,
Hallucination Rate) genuinely need semantic comparison against a gold
answer/context, so those go through one combined LLM-judge call per
question (one call instead of four keeps this from dominating benchmark
cost/latency, and a single judge keeps the four verdicts self-consistent).
"""
import re

from app.core import config, llm

JUDGE_SYSTEM = (
    "You are a grader for an Indian financial-QA benchmark. Given a question, the gold "
    "(ground-truth) answer, the retrieved context, and a generated answer, judge:\n"
    "- correct: does the generated answer match the gold answer's substance? Grade on factual "
    "substance, not exact wording — a differently-phrased, reordered, or more detailed answer "
    "is still correct as long as the core fact(s)/figure(s) the gold answer asserts are present "
    "and not contradicted. Only mark incorrect if a required fact/figure is wrong, missing, or "
    "contradicted, or the answer is a refusal ('insufficient documentation') when the gold "
    "answer shows the fact was answerable.\n"
    "- faithfulness_pct: of the factual claims in the generated answer, what percent are "
    "directly supported by the retrieved context (0-100)?\n"
    "- relevance_pct: how well does the generated answer address the question, regardless of "
    "correctness (0-100)?\n"
    "- hallucinated: does the answer state any fact not present in the retrieved context and "
    "not a valid inference from it?\n"
    'Respond JSON: {"correct": bool, "faithfulness_pct": number, "relevance_pct": number, '
    '"hallucinated": bool}.'
)

_NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")


def judge_answer(question: str, gold_answer: str, context: str, generated_answer: str) -> dict:
    user = (
        f"Question: {question}\n\nGold answer: {gold_answer}\n\n"
        f"Retrieved context:\n{context[:6000]}\n\nGenerated answer:\n{generated_answer}"
    )
    try:
        result = llm.complete_json(JUDGE_SYSTEM, user, max_tokens=300)
    except Exception:
        result = {"correct": False, "faithfulness_pct": 0.0, "relevance_pct": 0.0, "hallucinated": True}
    return result


def extract_number(text: str) -> float | None:
    """First number found — kept for callers that just want *a* number."""
    match = _NUM_RE.search(text.replace(",", ""))
    return float(match.group().replace(",", "")) if match else None


def extract_numbers(text: str) -> list[float]:
    """Every number in the text, in order. A generated answer often restates
    the question (e.g. "for FY 2024-25...") before giving the actual figure —
    checking only the first extracted number would grade against "2024"
    instead of the real answer, so grading needs the full set."""
    out = []
    for m in _NUM_RE.finditer(text.replace(",", "")):
        try:
            out.append(float(m.group()))
        except ValueError:
            continue
    return out


def numerical_match(expected_value: float, generated_answer: str, tolerance_pct: float = 0.1) -> bool:
    candidates = extract_numbers(generated_answer)
    if not candidates:
        return False
    if expected_value == 0:
        return any(abs(v) < 1e-9 for v in candidates)
    return any(abs(v - expected_value) / abs(expected_value) * 100 <= tolerance_pct for v in candidates)


def recall_at_k(retrieved_sources: list[str], relevant_sources: list[str]) -> float | None:
    if not relevant_sources:
        return None
    hit = len(set(retrieved_sources) & set(relevant_sources))
    return hit / len(relevant_sources)


def precision_at_k(retrieved_sources: list[str], relevant_sources: list[str], k: int) -> float | None:
    if not relevant_sources or not retrieved_sources:
        return None
    top_k = retrieved_sources[:k]
    hit = len(set(top_k) & set(relevant_sources))
    return hit / len(top_k)


def reciprocal_rank(retrieved_sources_ranked: list[str], relevant_sources: list[str]) -> float | None:
    if not relevant_sources:
        return None
    for rank, source in enumerate(retrieved_sources_ranked, start=1):
        if source in relevant_sources:
            return 1.0 / rank
    return 0.0


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens / 1e6) * config.COST_PER_M_INPUT + (output_tokens / 1e6) * config.COST_PER_M_OUTPUT


def compute_question_metrics(question: dict, retrieved_sources_ranked: list[str], context: str,
                               generated_answer: str, latency_s: float, input_tokens: int,
                               output_tokens: int) -> dict:
    relevant_sources = question.get("relevant_sources", [])
    judged = judge_answer(question["question"], question.get("gold_answer", ""), context, generated_answer)

    numerical_ok = None
    if question.get("is_numerical") and question.get("expected_value") is not None:
        numerical_ok = numerical_match(question["expected_value"], generated_answer, question.get("tolerance_pct", 0.1))

    execution_ok = None
    if question.get("is_executable") and question.get("expected_value") is not None:
        execution_ok = numerical_ok  # PoT's numeric result is graded the same way

    return {
        "recall_at_k": recall_at_k(retrieved_sources_ranked, relevant_sources),
        "precision_at_k": precision_at_k(retrieved_sources_ranked, relevant_sources, config.TOP_K),
        "reciprocal_rank": reciprocal_rank(retrieved_sources_ranked, relevant_sources),
        "correct": bool(judged.get("correct", False)),
        "numerical_correct": numerical_ok,
        "execution_correct": execution_ok,
        "faithfulness_pct": float(judged.get("faithfulness_pct", 0.0)),
        "relevance_pct": float(judged.get("relevance_pct", 0.0)),
        "hallucinated": bool(judged.get("hallucinated", True)),
        "latency_s": latency_s,
        "total_tokens": input_tokens + output_tokens,
        "cost_usd": cost_usd(input_tokens, output_tokens),
        "is_adversarial": bool(question.get("is_adversarial", False)),
    }
