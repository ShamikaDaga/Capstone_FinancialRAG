"""Recursively parse India_Financial_Corpus into (text, metadata) records.

Speed choices (this is the ~500-PDF bottleneck the user asked to optimize):
- PyMuPDF (fitz) instead of pdfplumber for the main text pass: C-backed,
  roughly an order of magnitude faster on scanned-annual-report-sized PDFs.
- fitz's built-in page.find_tables() for table -> markdown, no extra
  camelot/tabula dependency and no second parse pass over the same page.
- One process per PDF via multiprocessing.Pool (embarrassingly parallel;
  parsing is CPU-bound, not I/O-bound, so this is the single biggest win).
- Per-file disk cache keyed on (relpath, mtime, size) so a re-run after an
  interrupt only reparses files that actually changed.
"""
import hashlib
import json
import multiprocessing as mp
from dataclasses import asdict, dataclass
from pathlib import Path

import fitz  # PyMuPDF
import pandas as pd

from app.core import config


# One document after reading: where it is from, its folder names and the full text.
@dataclass
class ParsedDoc:
    source: str        # path relative to corpus root
    category: str      # e.g. "1_NIFTY50_Annual_Reports"
    company: str        # ticker/folder name, "" if not applicable
    text: str           # full text with inline markdown tables


# Name of the saved copy of a parsed file. It changes if the file changes.
def _cache_key(path: Path) -> Path:
    stat = path.stat()
    h = hashlib.md5(f"{path}|{stat.st_mtime}|{stat.st_size}".encode()).hexdigest()
    return config.CACHE_DIR / "parsed" / f"{h}.json"


# Gets the category and company from the folder path of the file.
def _category_and_company(rel: Path) -> tuple[str, str]:
    parts = rel.parts
    category = parts[0] if parts else ""
    company = parts[1] if len(parts) > 2 else ""
    return category, company


_TABLE_DIGIT_RATIO = 0.06  # page.find_tables() is ~100x the cost of get_text(); skip it on prose pages


# Quick check if a page has many digits. Table finding is slow, so we do it only on those pages.
def _looks_tabular(text: str) -> bool:
    if len(text) < 20:
        return False
    return sum(c.isdigit() for c in text) / len(text) >= _TABLE_DIGIT_RATIO


# Reads a PDF page by page. Pages with many numbers also get their tables converted to text.
def _parse_pdf(path: Path) -> str:
    chunks = []
    with fitz.open(path) as doc:
        for page in doc:
            text = page.get_text("text")
            chunks.append(text)
            if not config.PARSE_EXTRACT_TABLES or not _looks_tabular(text):
                continue
            try:
                tables = page.find_tables()
                for t in tables.tables:
                    chunks.append(t.to_markdown())
            except Exception:
                pass  # a handful of malformed pages shouldn't kill the whole doc
    return "\n".join(chunks)


# Reads a csv or excel file and turns it into a text table.
def _parse_tabular(path: Path) -> str:
    try:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)
    except Exception as e:
        return f"[failed to parse {path.name}: {e}]"
    return df.to_markdown(index=False)


# Parses a single file. If it was already parsed before, the saved copy is used.
def _parse_one(path_str: str) -> dict:
    path = Path(path_str)
    rel = path.relative_to(config.CORPUS_DIR)
    cache_path = _cache_key(path)
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    if path.suffix.lower() == ".pdf":
        text = _parse_pdf(path)
    elif path.suffix.lower() in (".csv", ".xlsx", ".xls"):
        text = _parse_tabular(path)
    else:
        text = ""

    category, company = _category_and_company(rel)
    record = asdict(ParsedDoc(source=rel.as_posix(), category=category, company=company, text=text))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(record), encoding="utf-8")
    return record


# Finds all pdf, csv and excel files in the corpus folder.
def iter_corpus_files():
    exts = {".pdf", ".csv", ".xlsx", ".xls"}
    yield from (p for p in config.CORPUS_DIR.rglob("*") if p.suffix.lower() in exts)


# Parses all the files. It uses several processes at the same time to save time.
def parse_corpus(n_proc: int = None) -> list[ParsedDoc]:
    files = [str(p) for p in iter_corpus_files()]
    n_proc = n_proc or config.N_PROC
    if n_proc <= 1 or len(files) < 4:
        records = [_parse_one(f) for f in files]
    else:
        with mp.Pool(n_proc) as pool:
            records = pool.map(_parse_one, files)
    return [ParsedDoc(**r) for r in records if r["text"].strip()]


if __name__ == "__main__":
    import time
    t0 = time.time()
    docs = parse_corpus()
    print(f"parsed {len(docs)} documents in {time.time() - t0:.1f}s")
