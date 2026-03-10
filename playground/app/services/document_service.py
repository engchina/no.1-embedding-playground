"""Document processing service - text chunking strategies for RAG."""

import re


def chunk_by_sentences(text: str, max_chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into chunks by sentence boundaries with overlap."""
    sentences = re.split(r"(?<=[。．.！？\n])", text)
    sentences = [s.strip() for s in sentences if s.strip()]

    chunks = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) > max_chunk_size and current:
            chunks.append(current.strip())
            # Overlap: keep the last portion
            if overlap > 0 and len(current) > overlap:
                current = current[-overlap:] + sentence
            else:
                current = sentence
        else:
            current += sentence

    if current.strip():
        chunks.append(current.strip())

    return chunks


def chunk_by_characters(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into fixed-size character chunks with overlap."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end].strip())
        start = end - overlap
    return [c for c in chunks if c]


def chunk_by_paragraphs(text: str) -> list[str]:
    """Split text by paragraph (double newline or blank line)."""
    paragraphs = re.split(r"\n\s*\n", text)
    return [p.strip() for p in paragraphs if p.strip()]


def chunk_by_slides(text: str) -> list[str]:
    """Split text by slide markers (---  or === or page breaks)."""
    slides = re.split(r"(?:^|\n)(?:---+|===+|■|\f)", text)
    return [s.strip() for s in slides if s.strip()]


def decompose_query(query: str) -> dict:
    """Decompose a query into various granularity levels for Q2 analysis.

    Returns different breakdowns:
    - full: the whole query as one unit
    - characters: individual characters
    - morphemes: approximate word/morpheme boundaries (simple heuristic)
    - bigrams: character bigrams
    - substrings: all substrings of length 2+
    """
    # Full query
    full = query.strip()

    # Individual characters (excluding whitespace)
    characters = [c for c in full if not c.isspace()]

    # Simple morpheme-like segmentation (CJK aware)
    # Groups consecutive CJK chars into 2-char pairs, keeps ASCII words together
    morphemes = _segment_morphemes(full)

    # Character bigrams
    clean = full.replace(" ", "")
    bigrams = [clean[i : i + 2] for i in range(len(clean) - 1)]

    return {
        "full": full,
        "characters": characters,
        "morphemes": morphemes,
        "bigrams": bigrams,
    }


def _segment_morphemes(text: str) -> list[str]:
    """Heuristic morpheme segmentation for CJK + Latin text.

    This is a simple approach - real tokenization would use MeCab/Sudachi etc.
    Groups CJK characters into 2-character pairs as a rough approximation.
    """
    segments = []
    current = ""
    prev_type = None

    for char in text:
        if char.isspace():
            if current:
                segments.append(current)
                current = ""
                prev_type = None
            continue

        char_type = _char_type(char)

        if prev_type is not None and char_type != prev_type:
            if current:
                segments.append(current)
            current = char
        elif char_type == "cjk" and len(current) >= 2:
            segments.append(current)
            current = char
        else:
            current += char

        prev_type = char_type

    if current:
        segments.append(current)

    return segments


def _char_type(c: str) -> str:
    """Classify character type."""
    cp = ord(c)
    if (
        (0x4E00 <= cp <= 0x9FFF)
        or (0x3400 <= cp <= 0x4DBF)
        or (0x3040 <= cp <= 0x309F)
        or (0x30A0 <= cp <= 0x30FF)
    ):
        return "cjk"
    if c.isascii() and c.isalpha():
        return "latin"
    if c.isdigit():
        return "digit"
    return "other"
