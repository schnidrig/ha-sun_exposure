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


MEASURING = Path(__file__).parent.parent / "docs" / "awnings-measuring.md"


def _section_blocks(heading: str) -> list[dict]:
    """The YAML blocks under a heading of docs/awnings-measuring.md, up to the
    next heading of the same or a higher level (not counting lines in code
    blocks)."""
    level = len(heading.split(" ")[0])
    lines, inside, fenced = [], False, False
    for line in MEASURING.read_text().splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#+ ", line):
            if inside and len(line.split(" ")[0]) <= level:
                break
            inside = inside or line == heading
        if inside:
            lines.append(line)
    blocks = re.findall(r"```yaml\n(.*?)```", "\n".join(lines), re.DOTALL)
    return [yaml.safe_load(block) for block in blocks]


def test_two_facades_yaml_is_valid() -> None:
    """The patio roof placed on the wall, in docs/awnings-measuring.md."""
    from custom_components.sun_exposure.schema import FACADE_SCHEMA

    (roof, *_) = _section_blocks("## Two facades")
    assert FACADE_SCHEMA(roof)["placed"]["facade"] == "South"


def test_corner_yaml_is_the_tested_example() -> None:
    """The terrace in a corner (docs/awnings-measuring.md) is tests/const.py's
    corner example, which test_awning.py tests, and valid."""
    from custom_components.sun_exposure.schema import (
        AREA_SCHEMA,
        AWNING_SCHEMA,
        FACADE_SCHEMA,
    )

    from .const import (
        CORNER_EAST,
        CORNER_EAST_AWNING,
        CORNER_KITCHEN,
        CORNER_LIVING_ROOM,
        CORNER_SOUTH,
        CORNER_SOUTH_AWNING,
        CORNER_TABLE,
    )

    blocks = _section_blocks("### A terrace in a corner")
    south, east, living, kitchen, south_awning, east_awning, table = blocks
    assert (south, east) == (CORNER_SOUTH, CORNER_EAST)
    for block, window in ((living, CORNER_LIVING_ROOM), (kitchen, CORNER_KITCHEN)):
        assert block == {
            "position": window["position"],
            "glass_width": window["glass_width"],
        }
        WINDOW_SCHEMA(window)
    assert (south_awning, east_awning) == (CORNER_SOUTH_AWNING, CORNER_EAST_AWNING)
    assert table == CORNER_TABLE
    for facade in (south, east):
        FACADE_SCHEMA(facade)
    for awning in (south_awning, east_awning):
        AWNING_SCHEMA(awning)
    AREA_SCHEMA(table)


def test_measuring_figures_yaml_is_the_figures_example() -> None:
    """The YAML under the first two figures of docs/awnings-measuring.md is
    tests/const.py's example, which the figures draw: the view from above
    (the facade, the windows' positions, the awning's part, the table) and
    the whole awning from the side."""
    from .const import (
        TERRACE_AWNING,
        TERRACE_FACADE,
        TERRACE_KITCHEN,
        TERRACE_LIVING_ROOM,
        TERRACE_TABLE,
    )

    facade, living, kitchen, awning, table = _section_blocks(
        "## Facades and the height zero"
    )
    assert facade == TERRACE_FACADE
    for block, window in ((living, TERRACE_LIVING_ROOM), (kitchen, TERRACE_KITCHEN)):
        assert block == {
            "position": window["position"],
            "glass_width": window["glass_width"],
        }
    assert awning["edge"] == [TERRACE_AWNING["edge"][-1]]
    assert {k: v for k, v in awning.items() if k != "edge"} == {
        k: TERRACE_AWNING[k] for k in awning if k != "edge"
    }
    assert table == TERRACE_TABLE
    (whole,) = _section_blocks("### The lower edge of the valance")
    assert whole == TERRACE_AWNING


def test_area_figure_yaml_is_the_figures_example() -> None:
    """The table under the area figure of docs/awnings-measuring.md is
    tests/const.py's, which the figure draws, and the form's rectangle the
    text gives makes the same corners."""
    from custom_components.sun_exposure.config_flow_awnings import area_input

    from .const import TERRACE_TABLE

    (table,) = _section_blocks("## An area")
    assert table == TERRACE_TABLE
    made = area_input(
        "Table",
        {
            "facade": "South",
            "level": -0.15,
            "height": 0.75,
            "rectangle": {"offset": 0, "out": 1.2, "rect_width": 2, "rect_depth": 1},
        },
    )
    assert made["corners"] == TERRACE_TABLE["corners"]
