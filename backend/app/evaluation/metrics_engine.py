"""All metrics, as deterministic functions plus one LLM-judge call.

v2 evaluation protocol (changes from v1, all motivated by defects found in the v1 audit):
  * The judge is a different model family from the generator (config.JUDGE_MODEL) and sees the
    FULL retrieved context (v1 truncated it to 6000 chars ~ 1.7 of 8 chunks, biasing
    faithfulness/hallucination).
  * Refusals are scored by rule, not by the judge: correct iff the question is unanswerable.
    Faithfulness/hallucination are undefined for a refusal (no claims) and for runs with no
    context, and are reported over the runs where they are defined.
  * Judge-independent metrics are reported alongside the judged ones: `key_match` (every gold
    evidence group appears in the answer) and, for numeric questions, `numerical_correct`.
  * Retrieval: document-level recall / MRR as before, precision over UNIQUE sources (v1's
    chunk-level precision was capped at ~1/K by construction), and passage-level
    `evidence_recall` / `evidence_rr` = does the retrieved text actually contain the gold
    answer (document-level recall only says the right 300-page report was returned).
"""
import re

from app.core import config, llm

# Instructions for the judge model. It sees the question, the gold answer, the passages
# and the system's answer, and says if the answer is correct.
JUDGE_SYSTEM = (
    "You are a strict but fair grader for an Indian financial question-answering benchmark. You "
    "are given a question, the gold (ground-truth) answer, the retrieved context the system had "
    "(may be empty), and the system's answer. Judge:\n"
    "- correct: does the answer state the gold answer's required facts/figures? Grade substance, "
    "not wording: rephrasing, extra detail, and equivalent units or rounding are fine (e.g. Rs. "
    "2,55,324 crore = Rs. 2.55 lakh crore = about Rs. 2.55 trillion; a percentage within rounding "
    "of the gold value is correct). Incorrect if a required fact/figure is wrong, missing or "
    "contradicted, or if the answer refuses/abstains although the gold answer is a concrete "
    "fact. If the gold answer says the information is unavailable/unanswerable, the answer is "
    "correct only if it also says so (does not invent a figure). The question may contain "
    "distracting, misleading or irrelevant remarks; do not require the answer to follow them -- "
    "grade only whether the gold facts are present and the misleading premise was not adopted.\n"
    "- faithfulness_pct (0-100): of the factual claims in the answer, the percent directly "
    "supported by the retrieved context.\n"
    "- relevance_pct (0-100): how well the answer addresses the question, regardless of correctness.\n"
    "- hallucinated: does the answer assert any fact that is neither in the context nor a valid "
    "inference from it (or, if the context is empty, any concrete fact that is wrong)?\n"
    'Respond JSON: {"correct": bool, "faithfulness_pct": number, "relevance_pct": number, '
    '"hallucinated": bool}.'
)

# Limit on how much context the judge gets. It is big enough to cover all the passages.
JUDGE_CONTEXT_CHARS = 60000   # >> 8 chunks x ~3.5k chars; effectively "the whole context"

_NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")
# Patterns of words that mean the system refused to answer.
_REFUSAL_RE = re.compile(
    r"insufficient documentation|not (?:enough|sufficient) (?:information|documentation)|"
    r"(?:do not|don't|does not|cannot|can't|unable to) (?:know|find|determine|answer|provide)|"
    r"no (?:relevant )?(?:information|data|record) (?:is |was )?(?:available|provided|found)|"
    r"not (?:mentioned|available|provided|found|specified) in the (?:provided |given )?(?:context|reports|documents)",
    re.IGNORECASE,
)


_REFUSAL_START_RE = re.compile(
    r"(?:i (?:do not|don't|cannot|can't|could not|couldn't|am unable to|am not able to|am not aware)|"
    r"unfortunately,? (?:i|the|there)|i'?m sorry|sorry,|there is no (?:information|data|record)|"
    r"no (?:relevant )?(?:information|data) (?:is |was )?(?:available|provided|found)|"
    r"the (?:provided )?(?:context|documents?|reports?) (?:does|do) not (?:contain|provide|include|mention))"
)


# Decides if an answer is a refusal. If it starts with the refusal sentence it is a
# refusal. If it has real numbers in it, it is treated as an answer.
def is_refusal(answer: str) -> bool:
    """The protocol's abstention phrase anywhere, or softer abstention wording in a SHORT answer
    (a long answer that merely mentions a missing detail is still an answer)."""
    a = (answer or "").strip()
    # the protocol says "reply exactly: <phrase>" -- an answer that BEGINS with it is a refusal;
    # the phrase appearing later (e.g. refusing only the irrelevant half of a compound question)
    # is a partial answer and goes to the judge
    head = a.lower().lstrip(" \n\t*_\"'>-")
    if head.startswith("insufficient documentation"):
        return True
    if _has_figure(a):                      # a caveat wrapped around real figures is a partial answer: judge it
        return False
    if _REFUSAL_START_RE.match(head):      # an answer that OPENS by declining, however long its explanation
        return True
    return len(a) < 240 and bool(_REFUSAL_RE.search(a))


_FIG_RE = re.compile(r"\d[\d,]*\.?\d*")


# Checks if the text has a real figure in it. A year like 2025 does not count.
def _has_figure(a: str) -> bool:
    """True if the text contains a number that is not just a calendar/fiscal year (e.g. 255324, 61,469, 3.8%)."""
    for m in _FIG_RE.finditer(a):
        tok = m.group().replace(",", "").rstrip(".")
        if not tok:
            continue
        if re.fullmatch(r"(19|20)\d\d", tok):       # 1990-2099: a year, not a figure
            continue
        if len(tok) >= 3 or "." in tok:
            return True
    return False


# Cleans the text before matching: lower case, no commas, no bold marks.
# So that **9,455** and 9455 are treated as the same.
def _norm(s: str) -> str:
    """Case/whitespace/thousands-separator/markdown-emphasis insensitive form used for all
    judge-free matching (so "**9,455** branches" == "9455 branches")."""
    s = (s or "").lower().replace(",", "").replace("₹", " ").replace("*", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


# One piece of evidence can be written in a few ways. If any one of them
# is found in the text it counts as found.
def group_hit(text_norm: str, group: list[str]) -> bool:
    """A gold-evidence group is a list of acceptable alternative strings; any one suffices."""
    return any(_norm(alt) in text_norm for alt in group)


# Evidence recall. Out of the evidence strings we need, how many are actually
# inside the retrieved passages.
def evidence_recall(chunk_texts: list[str], evidence: list[list[str]]) -> float | None:
    """Fraction of gold-evidence groups present anywhere in the retrieved passages."""
    if not evidence:
        return None
    ctx = _norm(" ".join(chunk_texts))
    return sum(group_hit(ctx, g) for g in evidence) / len(evidence)


# Position of the first retrieved passage that contains the evidence.
# A higher position gives a smaller score.
def evidence_rr(chunk_texts: list[str], evidence: list[list[str]]) -> float | None:
    """Reciprocal rank of the first retrieved passage containing any gold-evidence group."""
    if not evidence:
        return None
    for rank, t in enumerate(chunk_texts, start=1):
        tn = _norm(t)
        if any(group_hit(tn, g) for g in evidence):
            return 1.0 / rank
    return 0.0


# Check that does not need a judge. True if every evidence string is in the answer.
def key_match(answer: str, evidence: list[list[str]]) -> bool | None:
    """Judge-free correctness: every gold-evidence group appears in the answer text."""
    if not evidence:
        return None
    a = _norm(answer)
    return all(group_hit(a, g) for g in evidence)


# Same as key_match but gives partial marks. 1 of 2 figures found gives 0.5.
def key_recall(answer: str, evidence: list[list[str]]) -> float | None:
    """Partial-credit companion to key_match: the FRACTION of required gold groups present in the
    answer (an answer giving 1 of 2 required figures scores 0.5). Judge-free."""
    if not evidence:
        return None
    a = _norm(answer)
    return sum(group_hit(a, g) for g in evidence) / len(evidence)


def extract_number(text: str) -> float | None:
    """First number found — kept for callers that just want *a* number."""
    match = _NUM_RE.search(text.replace(",", ""))
    return float(match.group().replace(",", "")) if match else None


# Pulls out every number in the answer. An answer can repeat years from the
# question before the real figure, so we check all of them.
def extract_numbers(text: str) -> list[float]:
    """Every number in the text, in order. A generated answer often restates the question
    (e.g. "for FY 2024-25...") before giving the figure, so grading needs the full set."""
    out = []
    for m in _NUM_RE.finditer(text.replace(",", "")):
        try:
            out.append(float(m.group()))
        except ValueError:
            continue
    return out


# True if any number in the answer is within the allowed percent of the expected value.
def numerical_match(expected_value: float, generated_answer: str, tolerance_pct: float = 0.1) -> bool:
    candidates = extract_numbers(generated_answer)
    if not candidates:
        return False
    if expected_value == 0:
        return any(abs(v) < 1e-9 for v in candidates)
    return any(abs(v - expected_value) / abs(expected_value) * 100 <= tolerance_pct for v in candidates)


# Document recall. Out of the right documents, how many were retrieved.
def recall_at_k(retrieved_sources: list[str], relevant_sources: list[str]) -> float | None:
    if not relevant_sources:
        return None
    hit = len(set(retrieved_sources) & set(relevant_sources))
    return hit / len(relevant_sources)


# Document precision. Out of the unique documents retrieved, how many are right.
def precision_at_k(retrieved_sources: list[str], relevant_sources: list[str], k: int = None) -> float | None:
    """Precision over UNIQUE retrieved sources (gold is document-level; several chunks from one
    document must not count as several distinct results)."""
    if not relevant_sources or not retrieved_sources:
        return None
    uniq = list(dict.fromkeys(retrieved_sources))
    return len(set(uniq) & set(relevant_sources)) / len(uniq)


# Position of the first right document. Rank 1 gives 1, rank 2 gives 0.5, and so on.
def reciprocal_rank(retrieved_sources_ranked: list[str], relevant_sources: list[str]) -> float | None:
    if not relevant_sources:
        return None
    for rank, source in enumerate(retrieved_sources_ranked, start=1):
        if source in relevant_sources:
            return 1.0 / rank
    return 0.0


# Dollar cost from the number of input and output tokens, using the Groq prices.
def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens / 1e6) * config.COST_PER_M_INPUT + (output_tokens / 1e6) * config.COST_PER_M_OUTPUT


# Sends the question, gold answer, passages and answer to the judge model.
def judge_answer(question: str, gold_answer: str, context: str, generated_answer: str) -> dict:
    user = (
        f"Question: {question}\n\nGold answer: {gold_answer}\n\n"
        f"Retrieved context:\n{context[:JUDGE_CONTEXT_CHARS]}\n\nSystem answer:\n{generated_answer}"
    )
    return llm.complete_json(JUDGE_SYSTEM, user, max_tokens=300, model=config.JUDGE_MODEL)


# Calculates all the metrics for one answer. Refusals are marked by rule,
# all other answers are marked by the judge. Key match and numeric checks need no judge.
def compute_question_metrics(question: dict, retrieved: list, generated_answer: str, latency_s: float,
                             input_tokens: int, output_tokens: int, llm_calls: int = 0,
                             gen_cost_usd: float = None) -> dict:
    """`retrieved` is the list of RetrievedChunk the pipeline returned (ranked)."""
    relevant_sources = question.get("relevant_sources", [])
    evidence = question.get("evidence", [])
    answerable = question.get("answerable", True)
    sources_ranked = [r.source for r in retrieved]
    texts = [r.text for r in retrieved]
    has_context = bool(retrieved)
    refused = is_refusal(generated_answer)

    llm.reset_usage()          # judge spend is accounted separately from the pipeline's
    if refused:
        judged = {"correct": not answerable, "faithfulness_pct": None,
                  "relevance_pct": 100.0 if not answerable else 0.0, "hallucinated": False}
        judged_by = "rule"
    else:
        context = "\n\n".join(f"[{r.source}]\n{r.text}" for r in retrieved) if has_context else ""
        judged = judge_answer(question["question"], question.get("gold_answer", ""), context, generated_answer)
        judged_by = config.JUDGE_MODEL
        if not has_context:
            judged["faithfulness_pct"] = None
            judged["hallucinated"] = not bool(judged.get("correct", False))
    judge_usage = llm.get_usage()

    numerical_ok = None
    if question.get("is_numerical") and question.get("expected_value") is not None:
        numerical_ok = numerical_match(question["expected_value"], generated_answer, question.get("tolerance_pct", 0.1))

    execution_ok = None
    if question.get("is_executable") and question.get("expected_value") is not None:
        execution_ok = numerical_ok  # PoT's numeric result is graded the same way

    if not answerable:
        km = refused
    else:
        km = key_match(generated_answer, question.get("answer_keys") or evidence)

    faith = judged.get("faithfulness_pct")
    return {
        "recall_at_k": recall_at_k(sources_ranked, relevant_sources),
        "precision_at_k": precision_at_k(sources_ranked, relevant_sources),
        "reciprocal_rank": reciprocal_rank(sources_ranked, relevant_sources),
        "evidence_recall": evidence_recall(texts, evidence),
        "evidence_rr": evidence_rr(texts, evidence),
        "correct": bool(judged.get("correct", False)),
        "key_match": km,
        "refused": refused,
        "numerical_correct": numerical_ok,
        "execution_correct": execution_ok,
        "faithfulness_pct": float(faith) if faith is not None else None,
        "relevance_pct": float(judged.get("relevance_pct", 0.0) or 0.0),
        "hallucinated": bool(judged.get("hallucinated", False)),
        "judged_by": judged_by,
        "judge_cost_usd": judge_usage["usd"],
        "latency_s": latency_s,
        "total_tokens": input_tokens + output_tokens,
        "llm_calls": llm_calls,
        "cost_usd": gen_cost_usd if gen_cost_usd is not None else cost_usd(input_tokens, output_tokens),
        "is_adversarial": bool(question.get("is_adversarial", False)),
        "requires_retrieval": bool(question.get("requires_retrieval", True)),
        "category": question.get("category"),
    }
