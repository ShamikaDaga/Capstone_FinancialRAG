"""Fixed recursive chunking: 512 "tokens" (word-approximated, no tokenizer
dependency needed for this) with 10% overlap, uniform across every index."""
from dataclasses import dataclass

from app.core import config
from app.indexing.parser import ParsedDoc


# One piece of a document. chunk_id is the file name and the piece number.
@dataclass
class Chunk:
    chunk_id: str
    text: str
    source: str
    category: str
    company: str


# Cuts a text into pieces of 512 words, and each piece repeats 10% of the one before it.
def chunk_text(text: str, size: int = None, overlap_ratio: float = None) -> list[str]:
    size = size or config.CHUNK_SIZE_WORDS
    overlap_ratio = overlap_ratio if overlap_ratio is not None else config.CHUNK_OVERLAP_RATIO
    words = text.split()
    if not words:
        return []
    step = max(1, int(size * (1 - overlap_ratio)))
    return [" ".join(words[i:i + size]) for i in range(0, len(words), step) if words[i:i + size]]


# Cuts every document into chunks. All systems use the same chunks.
def chunk_corpus(docs: list[ParsedDoc]) -> list[Chunk]:
    chunks = []
    for doc in docs:
        for i, text in enumerate(chunk_text(doc.text)):
            chunks.append(Chunk(
                chunk_id=f"{doc.source}::{i}",
                text=text,
                source=doc.source,
                category=doc.category,
                company=doc.company,
            ))
    return chunks
