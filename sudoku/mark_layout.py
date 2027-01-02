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
# About where the fixed grid centers its first digit; the board passes the measured position.
GRID_INSET: tuple[float, float] = (0.21, 0.205)
# Corner marks move out to this inset only to clear two lines of center marks.
CROWDED_INSET: float = 0.135
CENTER_ROWS: tuple[float, float] = (0.38, 0.62)


@dataclass(frozen=True)
class MarkSpot:
    """Place one digit by its center, noting its type and whether neighbors crowd it."""

    digit: int
    x: float
    y: float
    tight: bool = False
    corner: bool = False


def row_spots(
    digits: list[int], y: float, pitch: float = PITCH, corner: bool = False
) -> list[MarkSpot]:
    """Center one row of up to five digits."""
    start: float = 0.5 - (len(digits) - 1) * pitch / 2
    return [
        MarkSpot(digit, start + position * pitch, y, pitch == PITCH, corner)
        for position, digit in enumerate(digits)
    ]


def corner_spots(
    digits: Iterable[int], centers: int = 0, inset: tuple[float, float] = GRID_INSET
) -> list[MarkSpot]:
    """Put up to six marks in the corners and edges, or split more between two full rows.

    Marks sit as far from the edges as in the fixed grid, unless the cell's ``centers``
    need two lines. Corners fill first, then the middles of the top and bottom edges, and
    marks always read in order, left to right along the top and then the bottom.
    """
    left, top = inset
    if centers > ROW_LIMIT:
        top = CROWDED_INSET
    columns: dict[int, tuple[float, ...]] = {
        0: (),
        1: (left,),
        2: (left, 1 - left),
        3: (left, 0.5, 1 - left),
    }
    ordered: list[int] = sorted(digits)
    half: int = max(min(len(ordered), 2), (len(ordered) + 1) // 2)
    if len(ordered) <= 6:
        return [
            MarkSpot(digit, x, y, corner=True)
            for row, y in ((ordered[:half], top), (ordered[half:], 1 - top))
            for digit, x in zip(row, columns[len(row)], strict=True)
        ]
    return row_spots(ordered[:half], top, corner=True) + row_spots(
        ordered[half:], 1 - top, corner=True
    )


def center_spots(digits: Iterable[int]) -> list[MarkSpot]:
    """Bunch marks in the middle, splitting evenly into two lines when one is too short."""
    ordered: list[int] = sorted(digits)
    if len(ordered) <= ROW_LIMIT:
        return row_spots(ordered, 0.5, SPREAD_PITCH if len(ordered) <= SPREAD_LIMIT else PITCH)
    half: int = (len(ordered) + 1) // 2
    return row_spots(ordered[:half], CENTER_ROWS[0]) + row_spots(ordered[half:], CENTER_ROWS[1])
