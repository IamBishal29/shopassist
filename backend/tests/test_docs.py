"""Docs stay honest: relative links and images resolve, and every learning note is indexed."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEARNING = ROOT / "docs" / "learning"
DOCS = [ROOT / "README.md", ROOT / "docs" / "ARCHITECTURE.md", LEARNING / "README.md"]

# [text](target) and ![alt](target); the target stops at whitespace, ")" or "#".
_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s#]+)(?:#[^)]*)?\)")


def relative_targets(markdown: str) -> list[str]:
    return [t for t in _LINK.findall(markdown) if not re.match(r"^[a-z]+:", t)]


def test_link_pattern_skips_urls_and_anchors() -> None:
    text = "[a](docs/x.md) ![g](img.gif) [b](https://e.com) [c](mailto:x) [d](y.md#part)"
    assert relative_targets(text) == ["docs/x.md", "img.gif", "y.md"]


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_relative_links_resolve(doc: Path) -> None:
    targets = relative_targets(doc.read_text(encoding="utf-8"))
    missing = [t for t in targets if not (doc.parent / t).exists()]
    assert missing == [], f"broken links in {doc.name}: {missing}"


def test_every_learning_note_is_indexed() -> None:
    index = (LEARNING / "README.md").read_text(encoding="utf-8")
    notes = sorted(p.name for p in LEARNING.glob("[0-9][0-9]-*.md"))
    assert notes, "no learning notes found"
    assert [n for n in notes if f"({n})" not in index] == []
