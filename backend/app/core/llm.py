"""Single shared Groq client. All pipelines and the metrics engine call
through here so temperature/seed/model stay identical (Section 3A).

v2 additions: thread-local usage accounting (the harness runs questions in parallel),
a process-wide real-dollar spend tracker with a hard cap, per-call model override (the
independent judge uses a different model family), and reasoning-model handling.
"""
import json
import re
import threading

import groq
from groq import Groq
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core import config


# Raised when the spending limit is reached.
class SpendCapExceeded(RuntimeError):
    """Raised (never retried) when cumulative spend reaches config.MAX_SPEND_USD."""


# Errors a pipeline may treat as "the model answered, but not in the expected format" and fall back from.
# API failures (groq.APIError, e.g. a billing restriction or an outage) and SpendCapExceeded are deliberately
# NOT in this tuple: swallowing them silently turned a dead API into recorded refusals (found in the
# second-model run, where 103 Program-of-Thought records made zero API calls).
PARSE_FALLBACK_ERRORS = (ValueError, KeyError, TypeError, AttributeError)

_client = None
_lock = threading.Lock()
_local = threading.local()

_spend_lock = threading.Lock()
_spend = {"usd": 0.0, "calls": 0, "by_model": {}}


# Creates the Groq client one time and reuses it.
def _get_client() -> Groq:
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                # fail fast on a hung connection (flaky network: a stalled TCP stream never errors) and
                # let the retry layer reissue the request; max_retries=0 so retries are all visible to us
                _client = Groq(timeout=45.0, max_retries=0)  # reads GROQ_API_KEY from env
    return _client


# Token and cost counts of the current thread, so each question is counted separately.
def _u() -> dict:
    if not hasattr(_local, "usage"):
        _local.usage = {"input_tokens": 0, "output_tokens": 0, "calls": 0, "usd": 0.0}
    return _local.usage


# Sets the counts to zero before a new question starts.
def reset_usage():
    _local.usage = {"input_tokens": 0, "output_tokens": 0, "calls": 0, "usd": 0.0}


def get_usage() -> dict:
    return dict(_u())


# Total money spent so far in this run, and the amount for each model.
def get_spend() -> dict:
    with _spend_lock:
        return {"usd": _spend["usd"], "calls": _spend["calls"], "by_model": dict(_spend["by_model"])}


# Looks up the price of a model.
def _price(model: str) -> tuple[float, float]:
    return config.MODEL_PRICES.get(model, (0.80, 4.00))


# Stops with an error if the total spend has reached the limit.
def _check_cap():
    if config.MAX_SPEND_USD > 0:
        with _spend_lock:
            if _spend["usd"] >= config.MAX_SPEND_USD:
                raise SpendCapExceeded(
                    f"spend cap ${config.MAX_SPEND_USD:.2f} reached (${_spend['usd']:.2f} spent)")


# Keeps us under the Groq tokens per minute limit. Requests wait their turn
# instead of all hitting the limit and failing together.
class _TokenPacer:
    """Client-side tokens-per-minute pacing shared by all threads, per model.

    Groq charges every request its prompt tokens plus the *requested* max completion tokens
    against a rolling 60 s window (250K/min per model here). Without pacing, N worker threads
    drain the window, then all retry at once after each 429 and keep it saturated (measured: the
    run's useful throughput fell to a fraction of the cap). The pacer admits a request only if its
    estimated charge fits under `fraction` of the limit, so workers queue instead of colliding."""

    def __init__(self, limit_per_min: int = 250_000, fraction: float = 0.93):
        self.cap = limit_per_min * fraction
        self._events: dict[str, list] = {}           # model -> [[timestamp, tokens], ...]
        self._cond = threading.Condition()

    def _used(self, model: str, now: float) -> float:
        ev = self._events.setdefault(model, [])
        while ev and now - ev[0][0] > 60.0:
            ev.pop(0)
        return sum(t for _, t in ev)

    # Waits until there is room in the last 60 seconds, then reserves the tokens.
    def acquire(self, model: str, est_tokens: int):
        """Block until est_tokens fits in the window, then reserve it; returns the reservation entry."""
        import time
        est = min(est_tokens, self.cap)              # a single oversized request still has to be allowed
        with self._cond:
            while True:
                now = time.time()
                if self._used(model, now) + est <= self.cap:
                    entry = [now, est]
                    self._events[model].append(entry)
                    return entry
                ev = self._events[model]
                wait = max(0.25, 60.0 - (now - ev[0][0]) + 0.05) if ev else 0.25
                self._cond.wait(timeout=min(wait, 5.0))

    def settle(self, entry, actual_tokens: int):
        with self._cond:
            entry[1] = actual_tokens
            self._cond.notify_all()


# Per-model tokens/minute ceiling. Paid tier here was 250K; a FREE-tier key is 8,000 (set GROQ_TPM_LIMIT=8000).
_pacer = _TokenPacer(limit_per_min=int(__import__("os").environ.get("GROQ_TPM_LIMIT", "250000")))

_RETRYABLE = (groq.APIConnectionError, groq.APITimeoutError, groq.InternalServerError)
_RETRY_HINT = re.compile(r"try again in (?:(\d+)m)?([\d.]+)s", re.IGNORECASE)


# How long to wait after a rate limit error. Uses the time Groq tells us.
def _rate_limit_sleep(err: Exception, attempt: int) -> float:
    """Seconds to wait after a 429, honouring Groq's own 'try again in 1m2.5s' hint."""
    import random
    m = _RETRY_HINT.search(str(err))
    hint = (int(m.group(1) or 0) * 60 + float(m.group(2))) if m else min(2.0 * (attempt + 1), 30.0)
    return min(hint, 90.0) + random.uniform(0.2, 1.5)


# Main function that every pipeline uses to call the model.
# It waits and tries again if the rate limit is hit.
def complete(system: str, user: str, max_tokens: int = None, model: str = None, headroom: int = 600) -> str:
    """Deterministic (temperature=0) single-turn completion. Returns text. Rate limits (429) are
    waited out patiently (per-model tokens-per-minute buckets are shared with concurrent jobs);
    transient connection/5xx errors get a short exponential backoff. `headroom` = extra completion
    tokens reserved for a reasoning model's hidden reasoning (Groq counts requested tokens)."""
    import time
    last = None
    for attempt in range(60):
        try:
            return _complete_once(system, user, max_tokens, model, headroom)
        except groq.RateLimitError as e:
            last = e
            time.sleep(_rate_limit_sleep(e, attempt))
    raise last


# Makes one real call to Groq, then adds up the tokens and the cost.
@retry(retry=retry_if_exception_type(_RETRYABLE), stop=stop_after_attempt(60),
       wait=wait_exponential(multiplier=1, min=1, max=30), reraise=True)   # rides out ~30 min network outages
def _complete_once(system: str, user: str, max_tokens: int = None, model: str = None, headroom: int = 600) -> str:
    _check_cap()
    model = model or config.LLM_MODEL
    max_tokens = max_tokens or config.LLM_MAX_TOKENS
    kwargs = {}
    if model.startswith("openai/gpt-oss"):
        # reasoning models spend completion tokens on hidden reasoning before the answer;
        # keep it short and leave headroom so the visible answer is never truncated to nothing
        kwargs["reasoning_effort"] = "low"
        max_tokens = max_tokens + headroom
    est = int((len(system) + len(user)) / 3.0) + max_tokens   # conservative: ~3 chars/token on numeric text
    entry = _pacer.acquire(model, est)
    try:
        resp = _get_client().chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            temperature=config.LLM_TEMPERATURE,
            seed=config.LLM_SEED,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            **kwargs,
        )
    except Exception:
        _pacer.settle(entry, 0)        # a failed request is not charged
        raise
    _pacer.settle(entry, (resp.usage.prompt_tokens if resp.usage else est - max_tokens) + max_tokens)
    if resp.usage:
        p_in, p_out = _price(model)
        usd = resp.usage.prompt_tokens / 1e6 * p_in + resp.usage.completion_tokens / 1e6 * p_out
        u = _u()
        u["input_tokens"] += resp.usage.prompt_tokens
        u["output_tokens"] += resp.usage.completion_tokens
        u["usd"] += usd
        with _spend_lock:
            _spend["usd"] += usd
            _spend["by_model"][model] = _spend["by_model"].get(model, 0.0) + usd
    _u()["calls"] += 1
    with _spend_lock:
        _spend["calls"] += 1
    content = resp.choices[0].message.content or ""
    return re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL)


# Same as complete but the reply must be JSON. If it cannot be read we ask once to fix it.
def complete_json(system: str, user: str, max_tokens: int = None, model: str = None) -> dict:
    """Same as complete() but asks for + parses strict JSON, with one repair retry."""
    text = complete(system + "\n\nRespond with ONLY a single valid JSON object, no prose.", user, max_tokens, model)
    try:
        return _parse_json(text)
    except (json.JSONDecodeError, ValueError):
        fixed = complete(
            "Fix this into a single valid JSON object. Respond with ONLY the JSON.",
            text,
            max_tokens,
            model,
        )
        return _parse_json(fixed)


# Reads JSON from the reply. If there is extra text, it takes just the part inside the braces.
def _parse_json(text: str) -> dict:
    text = _strip_fences(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            raise
        return json.loads(m.group(0))


# Removes the ``` marks that the model sometimes puts around JSON.
def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return text.strip()
