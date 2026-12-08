"""The complete windows in docs/describing-a-window.md are valid."""

from pathlib import Path
import re

import pytest
import yaml

from custom_components.sun_exposure.schema import WINDOW_SCHEMA

DOC = Path(__file__).parent.parent / "docs" / "describing-a-window.md"


def _windows() -> list[dict]:
    """The YAML blocks that are whole windows (with a name and openings)."""
    blocks = re.findall(r"```yaml\n(.*?)```", DOC.read_text(), re.DOTALL)
    windows = []
    for block in blocks:
        try:
            data = yaml.safe_load(block)
        except yaml.YAMLError:
            continue  # an excerpt, such as one with "..."
        if isinstance(data, dict) and {"name", "openings"} <= data.keys():
            windows.append(data)
    return windows


def test_docs_have_windows() -> None:
    """The quick start, the Living Room and the rose at least."""
    names = [window["name"] for window in _windows()]
    assert {"Living Room", "Rose"} <= set(names)
    assert len(names) >= 3


@pytest.mark.parametrize("window", _windows(), ids=lambda w: w["name"])
def test_doc_window_is_valid(window: dict) -> None:
    """Each window in the docs passes the same validation as Enter as YAML."""
    WINDOW_SCHEMA(window)
