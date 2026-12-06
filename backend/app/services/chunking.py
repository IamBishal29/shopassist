"""Split text into overlapping chunks that respect paragraph and sentence boundaries.

Guarantees: every chunk is at most `size` characters; no text is dropped; consecutive
chunks share up to `overlap` characters of whole sentences (or trailing words when no
sentence is short enough), so an answer that straddles a seam is still found whole.
"""

import re
from dataclasses import dataclass

DEFAULT_CHUNK_SIZE = 300  # characters (~60-80 tokens); calibrated in #8, see calibrate_retrieval
DEFAULT_CHUNK_OVERLAP = 60

# A sentence ends with . ! or ? followed by space and a likely sentence start.
# Lookahead keeps "e.g. refunds" and "v2.1" together.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class _Piece:
    text: str
    starts_paragraph: bool


def chunk_text(
    text: str, size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_CHUNK_OVERLAP
) -> list[str]:
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than size")

    paragraphs = [" ".join(p.split()) for p in _PARAGRAPH_BREAK.split(text)]
    paragraphs = [p for p in paragraphs if p]
    chunks: list[list[_Piece]] = []
    current: list[_Piece] = []

    for paragraph in paragraphs:
        paragraph_fits_whole = len(paragraph) <= size
        # Forced cuts inside a sentence leave room for the overlap carried into the next chunk,
        # but never shrink below half a chunk (a huge overlap must not shred words).
        cut_at = max(size // 2, size - overlap - 1)
        for index, piece in enumerate(_pieces(paragraph, size, cut_at)):
            candidate = [*current, piece]
            # Prefer a paragraph boundary: if this paragraph would fit whole in a fresh
            # chunk but not in the rest of this one, close the chunk now (if it is not tiny).
            start_fresh = (
                index == 0
                and paragraph_fits_whole
                and current
                and _length([*current, _Piece(paragraph, True)]) > size
                and _length(current) >= size // 2
            )
            if _length(candidate) <= size and not start_fresh:
                current = candidate
                continue
            chunks.append(current)
            current = [*_overlap_tail(current, overlap), piece]
            while len(current) > 1 and _length(current) > size:
                current.pop(0)  # overlap never pushes a chunk over the size limit

    if current:
        chunks.append(current)
    return [_render(c) for c in chunks if c]


def _pieces(paragraph: str, size: int, cut_at: int) -> list[_Piece]:
    """Sentences of one paragraph; a sentence longer than `size` is split at word gaps
    into parts of at most `cut_at` characters."""
    pieces: list[_Piece] = []
    for sentence in _SENTENCE_END.split(paragraph):
        parts = [sentence] if len(sentence) <= size else _split_long(sentence, cut_at)
        for part in parts:
            pieces.append(_Piece(part, starts_paragraph=not pieces))
    return pieces


def _split_long(sentence: str, size: int) -> list[str]:
    if len(sentence) <= size:
        return [sentence]
    parts: list[str] = []
    current = ""
    for word in sentence.split(" "):
        while len(word) > size:  # a "word" longer than a chunk (e.g. a URL): hard cut
            if current:
                parts.append(current)
                current = ""
            parts.append(word[:size])
            word = word[size:]
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= size:
            current = f"{current} {word}"
        else:
            parts.append(current)
            current = word
    if current:
        parts.append(current)
    return parts


def _overlap_tail(previous: list[_Piece], budget: int) -> list[_Piece]:
    """Trailing whole sentences of the previous chunk, at most `budget` characters."""
    if budget <= 0:
        return []
    tail: list[_Piece] = []
    for piece in reversed(previous):
        if _length([piece, *tail]) > budget:
            break
        tail.insert(0, piece)
    if tail:
        return tail
    # No whole sentence fits: carry the last words of the last sentence instead.
    words = previous[-1].text.split(" ")
    carried: list[str] = []
    while words and len(" ".join([words[-1], *carried])) <= budget:
        carried.insert(0, words.pop())
    return [_Piece(" ".join(carried), starts_paragraph=False)] if carried else []


def _render(pieces: list[_Piece]) -> str:
    out = pieces[0].text
    for piece in pieces[1:]:
        out += ("\n\n" if piece.starts_paragraph else " ") + piece.text
    return out


def _length(pieces: list[_Piece]) -> int:
    return len(_render(pieces)) if pieces else 0
