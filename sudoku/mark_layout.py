# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Positions for corner and center pencil marks, as fractions of a cell."""

from collections.abc import Iterable
from dataclasses import dataclass

CORNER_SIZE: float = 0.25
# Corners fill first. A fifth and sixth mark use the middles of the top and bottom edges.
CORNER_COLUMNS: dict[int, tuple[float, ...]] = {
    0: (),
    1: (0.2,),
    2: (0.2, 0.8),
    3: (0.2, 0.5, 0.8),
}
# The distance between neighboring digits, relative to their font size.
PITCH: float = 0.7
ROW_WIDTH: float = 0.92
CENTER_ROW_LIMIT: int = 5


@dataclass(frozen=True)
class MarkSpot:
    """Place one digit by its center, font size, and share of its row."""

    digit: int
    x: float
    y: float
    size: float

    @property
    def width(self) -> float:
        """Return the width a highlight can use without reaching the next digit."""
        return self.size * PITCH


def row_spots(digits: list[int], y: float, size: float) -> list[MarkSpot]:
    """Center one row of digits, shrinking them only when the row would not fit."""
    if not digits:
        return []
    size = min(size, ROW_WIDTH / (len(digits) * PITCH))
    start: float = 0.5 - (len(digits) - 1) * size * PITCH / 2
    return [
        MarkSpot(digit, start + position * size * PITCH, y, size)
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
            MarkSpot(digit, x, y, CORNER_SIZE)
            for row, y in ((ordered[:half], 0.2), (ordered[half:], 0.8))
            for digit, x in zip(row, CORNER_COLUMNS[len(row)], strict=True)
        ]
    return row_spots(ordered[:half], 0.2, CORNER_SIZE) + row_spots(ordered[half:], 0.8, CORNER_SIZE)


def center_spots(digits: Iterable[int], beside_corners: bool = False) -> list[MarkSpot]:
    """Bunch marks in the middle, staying on one line while corner marks share the cell."""
    ordered: list[int] = sorted(digits)
    if beside_corners:
        return row_spots(ordered, 0.5, 0.28)
    if len(ordered) <= CENTER_ROW_LIMIT:
        return row_spots(ordered, 0.5, 0.34)
    half: int = (len(ordered) + 1) // 2
    return row_spots(ordered[:half], 0.35, CORNER_SIZE) + row_spots(
        ordered[half:], 0.65, CORNER_SIZE
    )
