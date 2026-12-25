"""Show a walkthrough's blocks as slideshows when the documentation is built.

The screenshots come from ``runner``. Without them, a block is shown as a note.
"""

from html import escape
import json
from typing import Any

from .blocks import DOCS, MANIFEST, read_blocks


def format_guide(source: str, _language: str, _class: str, _options: dict[str, str], md: Any, **_kwargs: Any) -> str:
    """Return the slideshow of a ``guide`` block.

    pymdownx.superfences calls this with the block, and the page it is on.
    """
    key = next((block.key for block in read_blocks("\n".join(md.lines)) if block.source == source.strip()), None)
    for path in DOCS.rglob(MANIFEST):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if key in manifest["blocks"]:
            return _slideshow(manifest["blocks"][key], manifest["width"], manifest["height"])
    return '<p class="guide-placeholder"><em>The guide tests add the screenshots here.</em></p>'


def format_guide_setup(*_args: Any, **_kwargs: Any) -> str:
    """Return nothing, as a ``guide-setup`` block is only there for what comes after it."""
    return ""


def _slideshow(shots: list[dict[str, str]], width: int, height: int) -> str:
    """Return a slideshow, which guide-slideshow.js brings to life."""
    slides = "".join(
        f'<div class="guide-slide" data-label="{escape(shot["label"])}"'
        f' data-light-src="light/{shot["file"]}" data-dark-src="dark/{shot["file"]}">'
        f'<img class="guide-slide-img" alt="{escape(shot["label"])}" loading="lazy"></div>'
        for shot in shots
    )
    return (
        f'<div class="guide-slideshow" data-width="{width}" data-height="{height}">'
        f'<div class="guide-slides">{slides}</div>'
        '<div class="guide-controls">'
        '<button class="guide-prev" aria-label="Previous step">&lsaquo;</button>'
        '<span class="guide-counter"></span><span class="guide-label"></span>'
        '<button class="guide-next" aria-label="Next step">&rsaquo;</button>'
        "</div></div>"
    )
