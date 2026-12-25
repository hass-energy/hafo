"""Run every walkthrough in the documentation, which also takes its screenshots.

Run these with ``uv run pytest -m guide``.
"""

from pathlib import Path

import pytest

from tools.guides.blocks import find_guides
from tools.guides.runner import run_guide


@pytest.mark.guide
@pytest.mark.timeout(180)
@pytest.mark.parametrize("guide", find_guides(), ids=lambda guide: guide.stem)
def test_guide(guide: Path) -> None:
    """Everything a walkthrough says to do can be done, and does what it says."""
    assert run_guide(guide) > 0
