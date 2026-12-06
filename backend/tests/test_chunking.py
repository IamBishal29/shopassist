import itertools
import re

import pytest

from app.services.chunking import chunk_text

POLICY = """Returns policy. You can return any item within 30 days of delivery. Items must be unused and in the original packaging. Refunds are issued to the original payment method within 5 business days.

Cash on delivery. For COD orders we refund by bank transfer. Please share your account details with support. We never ask for your card PIN.

Shipping. Orders inside Dhaka arrive in 1-2 days. Orders outside Dhaka arrive in 3-5 days. Couriers call before delivery.

Damaged items. Report damage within 48 hours with a photo. We replace the item or refund it, your choice."""  # noqa: E501


def words(text: str) -> list[str]:
    return text.split()


def test_empty_and_whitespace_text_give_no_chunks() -> None:
    assert chunk_text("") == []
    assert chunk_text("  \n\n \n ") == []


def test_short_text_is_one_chunk_with_paragraphs_kept() -> None:
    assert chunk_text("First para.\n\nSecond para.") == ["First para.\n\nSecond para."]


def test_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        chunk_text("x", size=0)
    with pytest.raises(ValueError):
        chunk_text("x", size=100, overlap=100)


def split_sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", " ".join(text.split()))


@pytest.mark.parametrize("overlap", [0, 60])
def test_never_cuts_inside_a_sentence_when_sentences_fit(overlap: int) -> None:
    sentences = set(split_sentences(POLICY))

    for index, chunk in enumerate(chunk_text(POLICY, size=200, overlap=overlap)):
        pieces = split_sentences(chunk)
        if index > 0 and overlap:
            pieces = pieces[1:]  # a chunk may open with carried context (trailing words)
        for piece in pieces:
            assert piece in sentences, f"cut sentence: {piece!r}"


def test_prefers_paragraph_boundaries() -> None:
    chunks = chunk_text(POLICY, size=300, overlap=0)

    assert chunks[0].endswith("within 5 business days.")
    assert chunks[1].startswith("Cash on delivery.")


def test_consecutive_chunks_overlap_by_whole_sentences() -> None:
    chunks = chunk_text(POLICY, size=200, overlap=80)

    for previous, current in itertools.pairwise(chunks):
        first_sentence = re.split(r"(?<=[.!?])\s+", current)[0]
        assert first_sentence in previous, "next chunk should start with a carried sentence"


def test_long_single_paragraph_is_split_at_word_boundaries_with_overlap() -> None:
    paragraph = " ".join(f"word{i}" for i in range(400))  # ~3000 chars, no sentence ends

    chunks = chunk_text(paragraph, size=500, overlap=100)

    assert len(chunks) > 5
    assert all(len(c) <= 500 for c in chunks)
    assert all(set(words(c)) <= set(words(paragraph)) for c in chunks)  # no word cut in half
    assert set(words(chunks[0])) & set(words(chunks[1]))  # overlap present


def test_a_word_longer_than_the_chunk_is_hard_cut_without_losing_text() -> None:
    url = "https://example.com/" + "x" * 250

    chunks = chunk_text(f"See {url} for details.", size=100, overlap=10)

    assert all(len(c) <= 100 for c in chunks)
    assert url in "".join(chunks).replace(" ", "")


@pytest.mark.parametrize("size", [60, 120, 250, 800])
@pytest.mark.parametrize("overlap", [0, 20, 59])
def test_invariants_size_cap_and_no_text_lost(size: int, overlap: int) -> None:
    chunks = chunk_text(POLICY, size=size, overlap=overlap)

    assert all(0 < len(c) <= size for c in chunks)
    seen = [w for c in chunks for w in words(c)]
    for word in words(POLICY):
        assert word in seen
    if overlap == 0:  # without overlap, chunks are an exact, ordered partition
        assert seen == words(POLICY)
