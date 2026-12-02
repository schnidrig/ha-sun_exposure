"""Predict when the sun will shine through a window.

Pure computation, like exposure.py: given a window and a function that tells
the sun's position at any time, find the periods in which the window is
sunlit. calendar.py feeds it the same sun positions that sun.sun reports.

The search samples the time range in steps of STEP and, wherever the result
changes between two samples, narrows the transition down to PRECISION by
bisection. A sunlit period shorter than STEP can be missed; with two minutes,
that's far below what matters for a window.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from .exposure import SunExposure

# The sun's (azimuth, elevation) at a given time
type SunPosition = Callable[[datetime], tuple[float, float]]

# A sunlit period, from its start to its end
type Period = tuple[datetime, datetime]

STEP = timedelta(minutes=2)
PRECISION = timedelta(seconds=1)


def sunlit_periods(
    exposure: SunExposure,
    position: SunPosition,
    start: datetime,
    end: datetime,
    step: timedelta = STEP,
) -> list[Period]:
    """Return the periods between start and end in which the window is sunlit.

    A period that is already running at `start`, or still running at `end`, is
    cut off there.
    """

    def lit(when: datetime) -> bool:
        return exposure.is_sunlit(*position(when))

    periods: list[Period] = []
    was_lit = lit(start)
    period_start = start if was_lit else None
    time = start
    while time < end:
        following = min(time + step, end)
        is_lit = lit(following)
        if is_lit != was_lit:
            change = _transition(lit, time, following, was_lit)
            if is_lit:
                period_start = change
            elif period_start is not None:
                periods.append((period_start, change))
                period_start = None
            was_lit = is_lit
        time = following
    if period_start is not None and period_start < end:
        periods.append((period_start, end))
    return periods


def _transition(
    lit: Callable[[datetime], bool], before: datetime, after: datetime, was_lit: bool
) -> datetime:
    """Narrow down when `lit` changes between two times, to PRECISION.

    `lit(before)` is `was_lit` and `lit(after)` isn't. Returns the first
    time (rounded to whole seconds) at which the new state holds.
    """
    while after - before > PRECISION:
        middle = before + (after - before) / 2
        if lit(middle) == was_lit:
            before = middle
        else:
            after = middle
    if after.microsecond:
        after = after.replace(microsecond=0) + timedelta(seconds=1)
    return after


def merge(periods: list[Period]) -> list[Period]:
    """Join periods that touch, e.g. a period cut at midnight by a day boundary."""
    merged: list[Period] = []
    for start, end in sorted(periods):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


# A change of a sunshine sensor: when, and whether it's on from then
type Change = tuple[datetime, bool]


def sunshine_within(
    periods: list[Period], changes: list[Change], start: datetime, end: datetime
) -> timedelta:
    """How long, between start and end, the sun shone within the periods.

    changes: a sunshine sensor's changes in time order; it's on from each
    change marked on until the next change (or `end`). Before the first
    change, it counts as off.
    """
    total = timedelta()
    if not changes:
        return total
    ends = [when for when, _on in changes[1:]] + [end]
    for (since, on), until in zip(changes, ends, strict=True):
        if not on:
            continue
        a, b = max(since, start), min(until, end)
        for p_start, p_end in periods:
            lo, hi = max(a, p_start), min(b, p_end)
            if hi > lo:
                total += hi - lo
    return total
