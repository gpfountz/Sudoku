# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Positions for corner and center pencil marks, as fractions of a cell."""

from collections.abc import Iterable
from dataclasses import dataclass

# Every mark uses the Fixed Grid font size, as a share of the cell.
MARK_SIZE: float = 0.25
# The distance between neighboring digits in a row.
PITCH: float = 0.175
# Two or three center marks spread out, so a highlight does not reach the next digit.
SPREAD_PITCH: float = 0.27
SPREAD_LIMIT: int = 3
# Highlights in closely spaced rows are this wide, which ends them at the next digit.
TIGHT_HIGHLIGHT: float = 0.19
ROW_LIMIT: int = 5
# The four rows leave room for two lines of center marks between the corner marks.
TOP_ROW: float = 0.135
BOTTOM_ROW: float = 0.865
CENTER_ROWS: tuple[float, float] = (0.38, 0.62)
# Corners fill first. A fifth and sixth mark use the middles of the top and bottom edges.
CORNER_COLUMNS: dict[int, tuple[float, ...]] = {
    0: (),
    1: (0.16,),
    2: (0.16, 0.84),
    3: (0.16, 0.5, 0.84),
}


@dataclass(frozen=True)
class MarkSpot:
    """Place one digit by its center, noting whether neighbors leave it little room."""

    digit: int
    x: float
    y: float
    tight: bool = False


def row_spots(digits: list[int], y: float, pitch: float = PITCH) -> list[MarkSpot]:
    """Center one row of up to five digits."""
    start: float = 0.5 - (len(digits) - 1) * pitch / 2
    return [
        MarkSpot(digit, start + position * pitch, y, pitch == PITCH)
        for position, digit in enumerate(digits)
    ]


def corner_spots(digits: Iterable[int]) -> list[MarkSpot]:
    """Put up to six marks in the corners and edges, or split more between two full rows.

    Marks always read in order, left to right along the top and then the bottom.
    """
    ordered: list[int] = sorted(digits)
    half: int = max(min(len(ordered), 2), (len(ordered) + 1) // 2)
    if len(ordered) <= 6:
        return [
            MarkSpot(digit, x, y)
            for row, y in ((ordered[:half], TOP_ROW), (ordered[half:], BOTTOM_ROW))
            for digit, x in zip(row, CORNER_COLUMNS[len(row)], strict=True)
        ]
    return row_spots(ordered[:half], TOP_ROW) + row_spots(ordered[half:], BOTTOM_ROW)


def center_spots(digits: Iterable[int]) -> list[MarkSpot]:
    """Bunch marks in the middle, splitting evenly into two lines when one is too short."""
    ordered: list[int] = sorted(digits)
    if len(ordered) <= ROW_LIMIT:
        return row_spots(ordered, 0.5, SPREAD_PITCH if len(ordered) <= SPREAD_LIMIT else PITCH)
    half: int = (len(ordered) + 1) // 2
    return row_spots(ordered[:half], CENTER_ROWS[0]) + row_spots(ordered[half:], CENTER_ROWS[1])
