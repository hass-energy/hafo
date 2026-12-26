"""Tests for how walkthroughs end up in the documentation."""

from collections.abc import Callable
from dataclasses import dataclass
import json
from pathlib import Path

import pytest

from tools.guides import fence
from tools.guides.blocks import find_guides, read_blocks

PAGE = """# A page

```guide-setup
prepare()
```

```python
not_a_step()
```

```guide
step()
other()
```
"""


def test_blocks_of_a_page() -> None:
    """Only the blocks that say so are run, and their screenshots go out of date together."""
    setup, step = read_blocks(PAGE)
    assert (setup.source, setup.shown) == ("prepare()", False)
    assert (step.source, step.shown) == ("step()\nother()", True)
    assert step.key != setup.key
    assert step.key != read_blocks(PAGE.replace("prepare()", "prepare(1)"))[1].key


def test_there_are_guides() -> None:
    """Guides are found, so that running none of them isn't taken for success."""
    assert find_guides()


@dataclass
class _Page:
    lines: list[str]


@pytest.fixture
def show(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], str]:
    """Provide what the page's last block is shown as."""
    monkeypatch.setattr(fence, "DOCS", tmp_path)
    page = _Page([*PAGE.splitlines()])
    return lambda: fence.format_guide(read_blocks(PAGE)[1].source, "guide", "guide", {}, page)


def test_a_block_with_screenshots(show: Callable[[], str], tmp_path: Path) -> None:
    """Each step is a slide in both themes."""
    shots = [{"file": "001_a.png", "label": "Open <it>"}, {"file": "002_b.png", "label": "Done"}]
    manifest = {"width": 1280, "height": 800, "blocks": {read_blocks(PAGE)[1].key: shots}}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    html = show()
    assert html.count('class="guide-slide"') == 2
    assert 'data-dark-src="dark/001_a.png"' in html
    assert "Open &lt;it&gt;" in html


def test_a_block_without_screenshots(show: Callable[[], str]) -> None:
    """The documentation can be built without running the guides."""
    assert "guide-placeholder" in show()
    assert fence.format_guide_setup() == ""
