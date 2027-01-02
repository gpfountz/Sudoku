# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Positions for corner and center pencil marks, as fractions of a cell."""

from collections.abc import Iterable
from dataclasses import dataclass

from sudoku.corner_slots import Slots, slot_count

# Every mark uses the Fixed Grid font size, as a share of the cell.
MARK_SIZE: float = 0.25
# The distance between neighboring digits in a row.
PITCH: float = 0.175
# Two or three center marks spread out, so a highlight does not reach the next digit.
SPREAD_PITCH: float = 0.27
SPREAD_LIMIT: int = 3
# Highlights in closely spaced rows are this wide, which ends them at the next digit.
TIGHT_HIGHLIGHT: float = 0.19
# The same for the wider spacing of four corner marks in a row.
FOUR_HIGHLIGHT: float = 0.28
ROW_LIMIT: int = 5
# About where the fixed grid centers its first digit; the board passes the measured position.
GRID_INSET: tuple[float, float] = (0.21, 0.205)
# Corner marks move out to this inset only to clear two lines of center marks.
CROWDED_INSET: float = 0.135
# Columns for closer rows of corner marks: four above four, or five above four.
FOUR_COLUMNS: tuple[float, ...] = (0.17, 0.39, 0.61, 0.83)
FIVE_COLUMNS: tuple[float, ...] = tuple(0.5 + PITCH * step for step in (-2, -1, 0, 1, 2))
CENTER_ROWS: tuple[float, float] = (0.38, 0.62)


@dataclass(frozen=True)
class MarkSpot:
    """Place one digit by its center, noting its type and any narrowed highlight width."""

    digit: int
    x: float
    y: float
    highlight: float | None = None
    corner: bool = False


def row_spots(digits: list[int], y: float, pitch: float = PITCH) -> list[MarkSpot]:
    """Center one row of up to five digits."""
    start: float = 0.5 - (len(digits) - 1) * pitch / 2
    return [
        MarkSpot(digit, start + position * pitch, y, TIGHT_HIGHLIGHT if pitch == PITCH else None)
        for position, digit in enumerate(digits)
    ]


def corner_spots(
    digits: Iterable[int],
    slots: Slots,
    centers: int = 0,
    inset: tuple[float, float] = GRID_INSET,
) -> list[MarkSpot]:
    """Put each mark in its digit's slot, along the top edge and then the bottom edge.

    Six slots sit in the corners and edge middles, as far from the edges as in the fixed grid.
    Eight slots fill two closer rows of four, and nine put five above four. In every layout,
    marks move toward the top and bottom edges when the cell's ``centers`` need two lines.
    """
    left, top = inset
    if centers > ROW_LIMIT:
        top = CROWDED_INSET
    count: int = slot_count(slots)
    lower: tuple[float, ...] = (left, 0.5, 1 - left) if count == 6 else FOUR_COLUMNS
    upper: tuple[float, ...] = FIVE_COLUMNS if count == 9 else lower
    wide: float | None = None if count == 6 else FOUR_HIGHLIGHT
    places: list[tuple[float, float, float | None]] = [
        (x, top, TIGHT_HIGHLIGHT if count == 9 else wide) for x in upper
    ] + [(x, 1 - top, wide) for x in lower]
    return [MarkSpot(digit, *places[slots[digit - 1]], corner=True) for digit in sorted(digits)]


def center_spots(digits: Iterable[int]) -> list[MarkSpot]:
    """Bunch marks in the middle, splitting evenly into two lines when one is too short."""
    ordered: list[int] = sorted(digits)
    if len(ordered) <= ROW_LIMIT:
        return row_spots(ordered, 0.5, SPREAD_PITCH if len(ordered) <= SPREAD_LIMIT else PITCH)
    half: int = (len(ordered) + 1) // 2
    return row_spots(ordered[:half], CENTER_ROWS[0]) + row_spots(ordered[half:], CENTER_ROWS[1])
