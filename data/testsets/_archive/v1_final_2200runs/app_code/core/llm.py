"""Single shared Groq client. All pipelines and the metrics engine call
through here so temperature/seed/model stay identical (Section 3A)."""
import json
import threading

from groq import Groq
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core import config

_client = None
_lock = threading.Lock()
_usage_lock = threading.Lock()
_usage = {"input_tokens": 0, "output_tokens": 0}


def _get_client() -> Groq:
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = Groq()  # reads GROQ_API_KEY from env
    return _client


def reset_usage():
    with _usage_lock:
        _usage["input_tokens"] = 0
        _usage["output_tokens"] = 0


def get_usage() -> dict:
    with _usage_lock:
        return dict(_usage)


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=1, max=20))
def complete(system: str, user: str, max_tokens: int = None) -> str:
    """Deterministic (temperature=0) single-turn completion. Returns text."""
    resp = _get_client().chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=max_tokens or config.LLM_MAX_TOKENS,
        temperature=config.LLM_TEMPERATURE,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]
    )
    with _usage_lock:
        if resp.usage:
            _usage["input_tokens"] += resp.usage.prompt_tokens
            _usage["output_tokens"] += resp.usage.completion_tokens
    return resp.choices[0].message.content


def complete_json(system: str, user: str, max_tokens: int = None) -> dict:
    """Same as complete() but asks for + parses strict JSON, with one repair retry."""
    text = complete(system + "\n\nRespond with ONLY a single valid JSON object, no prose.", user, max_tokens)
    try:
        return json.loads(_strip_fences(text))
    except json.JSONDecodeError:
        fixed = complete(
            "Fix this into a single valid JSON object. Respond with ONLY the JSON.",
            text,
            max_tokens,
        )
        return json.loads(_strip_fences(fixed))


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return text.strip()
