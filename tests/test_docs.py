"""The complete windows in docs/describing-a-window.md and the awning example
in docs/awnings.md are valid."""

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
    """The Living Room and the rose at least."""
    names = [window["name"] for window in _windows()]
    assert {"Living Room", "Rose"} <= set(names)


@pytest.mark.parametrize("window", _windows(), ids=lambda w: w["name"])
def test_doc_window_is_valid(window: dict) -> None:
    """Each window in the docs passes the same validation as Enter as YAML."""
    WINDOW_SCHEMA(window)


AWNINGS = Path(__file__).parent.parent / "docs" / "awnings.md"


def _awning_blocks() -> list[dict]:
    blocks = re.findall(r"```yaml\n(.*?)```", AWNINGS.read_text(), re.DOTALL)
    return [yaml.safe_load(block) for block in blocks]


def test_awnings_yaml_is_valid() -> None:
    """The example in docs/awnings.md: a facade, a window position, an area
    and an awning, each valid, and the awning refers to the others."""
    from custom_components.sun_exposure.schema import (
        AREA_SCHEMA,
        AWNING_SCHEMA,
        FACADE_SCHEMA,
    )

    by_kind = {block.get("kind", "position"): block for block in _awning_blocks()}
    assert set(by_kind) == {"facade", "position", "area", "awning"}
    facade = FACADE_SCHEMA(by_kind["facade"])
    area = AREA_SCHEMA(by_kind["area"])
    awning = AWNING_SCHEMA(by_kind["awning"])
    window = next(w for w in _windows() if w["name"] == "Living Room")
    WINDOW_SCHEMA({**window, **by_kind["position"]})
    assert by_kind["position"]["position"]["facade"] == facade["name"]
    assert area["facade"] == awning["facade"] == facade["name"]
    assert area["name"] in awning["areas"]
    assert window["name"] in awning["windows"]


def test_awnings_yaml_is_the_figures_example() -> None:
    """The figures (docs/make_figures.py) draw tests/const.py's example: the
    same as the YAML in docs/awnings.md."""
    from .const import (
        TERRACE_AWNING,
        TERRACE_FACADE,
        TERRACE_LIVING_ROOM,
        TERRACE_TABLE,
    )

    by_kind = {block.get("kind", "position"): block for block in _awning_blocks()}
    assert by_kind["facade"] == TERRACE_FACADE
    assert by_kind["area"] == TERRACE_TABLE
    assert by_kind["awning"] == TERRACE_AWNING
    assert by_kind["position"] == {
        "position": TERRACE_LIVING_ROOM["position"],
        "glass_width": TERRACE_LIVING_ROOM["glass_width"],
    }
