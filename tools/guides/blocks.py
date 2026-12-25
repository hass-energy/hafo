"""The code in a walkthrough's Markdown.

A ``guide`` block is shown as a slideshow of what it did, and a
``guide-setup`` block isn't shown.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re

DOCS = Path(__file__).parents[2] / "docs"
MANIFEST = "manifest.json"
"""The file next to a walkthrough's screenshots that says which block each is from."""

_BLOCK = re.compile(r"^```guide(?P<setup>-setup)?[ \t]*\n(?P<source>.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)


@dataclass(frozen=True)
class Block:
    """One block of a walkthrough."""

    source: str
    shown: bool
    key: str
    """What its screenshots are filed under. It changes with any block of the page, as each goes on from the last."""


def read_blocks(markdown: str) -> list[Block]:
    """Return the blocks of a page, in order."""
    matches = list(_BLOCK.finditer(markdown))
    page = "\n---\n".join(match["source"].strip() for match in matches)
    return [
        Block(
            source=match["source"].strip(),
            shown=match["setup"] is None,
            key=hashlib.sha256(f"{page}\n===\n{index}".encode()).hexdigest()[:16],
        )
        for index, match in enumerate(matches)
    ]


def find_guides() -> list[Path]:
    """Return the walkthroughs, which are the pages there with blocks to run."""
    pages = sorted((DOCS / "walkthroughs").glob("*.md"))
    return [page for page in pages if read_blocks(page.read_text(encoding="utf-8"))]
