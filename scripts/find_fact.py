"""Search the cached parsed corpus text (no API, no embeddings) to verify gold facts.

    python scripts/find_fact.py --src TCS_AR_2025 --re "revenue from operations" --ctx 200 --max 5
    python scripts/find_fact.py --src INFY_AR_2025 --lit "26,713" --ctx 150
    python scripts/find_fact.py --list HDFCBANK          # list source docs whose path contains the string

Numbers are matched on raw text; use --norm to strip commas from both sides.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARSED = ROOT / "data" / "cache" / "parsed"
INDEX = ROOT / "data" / "cache" / "parsed_index.json"


def build_index() -> dict:
    if INDEX.exists():
        return json.loads(INDEX.read_text(encoding="utf-8"))
    idx = {}
    for p in PARSED.glob("*.json"):
        with open(p, encoding="utf-8") as f:
            head = f.read(600)
        m = re.search(r'"source":\s*"((?:[^"\\]|\\.)*)"', head)
        if m:
            idx[json.loads('"' + m.group(1) + '"')] = p.name
    INDEX.write_text(json.dumps(idx), encoding="utf-8")
    return idx


def load_text(name: str) -> str:
    return json.loads((PARSED / name).read_text(encoding="utf-8"))["text"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="substring of source path")
    ap.add_argument("--re", dest="regex")
    ap.add_argument("--lit", help="literal substring")
    ap.add_argument("--ctx", type=int, default=150)
    ap.add_argument("--max", type=int, default=6)
    ap.add_argument("--list", help="list sources containing this substring")
    ap.add_argument("--norm", action="store_true", help="strip commas from text and pattern")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    idx = build_index()
    if args.list:
        for s in sorted(idx):
            if args.list.lower() in s.lower():
                print(s)
        return
    srcs = [s for s in idx if args.src and args.src.lower() in s.lower()]
    if not srcs:
        print("no source matches")
        return
    for s in srcs:
        text = load_text(idx[s])
        hay = text.replace(",", "") if args.norm else text
        if args.lit:
            pat = re.compile(re.escape(args.lit.replace(",", "") if args.norm else args.lit), re.I)
        else:
            pat = re.compile(args.regex.replace(",", "") if args.norm else args.regex, re.I)
        ms = list(pat.finditer(hay))
        print(f"=== {s}  ({len(text):,} chars, {len(ms)} matches)")
        for m in ms[: args.max]:
            a, b = max(0, m.start() - args.ctx), min(len(hay), m.end() + args.ctx)
            print("  ...", hay[a:b].replace("\n", " | "), "...")
            print()


if __name__ == "__main__":
    main()
