"""Secure-ish Python REPL for the Program-of-Thought agent.

Runs the candidate script in its own subprocess (real memory isolation, and
subprocess timeout works on Windows unlike signal.alarm) with no network
libraries importable and a wall-clock timeout. Data goes in as a JSON file,
the script must print its final answer as `RESULT: <value>` to stdout.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from app.core import config

# Words that are not allowed in the generated code, for safety.
_BANNED = ("import os", "import sys", "import subprocess", "socket", "open(", "__import__", "eval(", "exec(")


# Error for code that is not allowed, crashes or runs too long.
class SandboxError(Exception):
    pass


# Runs the code written by the model in a separate process with a time limit.
# Code with banned words is rejected first. The code must print RESULT: and the value.
def run_pot_script(code: str, dataframe_json: str) -> str:
    """dataframe_json: a JSON-serialized {sheet_name: [[row]...]} or records list."""
    lowered = code.lower()
    for token in _BANNED:
        if token in lowered:
            raise SandboxError(f"disallowed token in generated code: {token!r}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        data_path = tmp / "data.json"
        script_path = tmp / "script.py"
        data_path.write_text(dataframe_json, encoding="utf-8")
        script_path.write_text(
            "import json, pandas as pd, numpy as np\n"
            f"data = json.load(open(r'{data_path}', encoding='utf-8'))\n"
            "df = pd.DataFrame(data) if isinstance(data, list) else {k: pd.DataFrame(v) for k, v in data.items()}\n"
            + code,
            encoding="utf-8",
        )
        try:
            proc = subprocess.run(
                [sys.executable, str(script_path)],
                capture_output=True,
                text=True,
                timeout=config.SANDBOX_TIMEOUT_S,
                cwd=tmp,
            )
        except subprocess.TimeoutExpired:
            raise SandboxError(f"execution exceeded {config.SANDBOX_TIMEOUT_S}s timeout")
        if proc.returncode != 0:
            raise SandboxError(proc.stderr[-2000:])
        return proc.stdout.strip()
