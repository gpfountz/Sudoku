# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Pairs and triples in the player's own marks, and what they rule out nearby."""

from dataclasses import dataclass
from itertools import combinations

from sudoku.engine import UNITS
from sudoku.hint_types import unit_name
from sudoku.model import Game


@dataclass(frozen=True)
class LockedSet:
    """Two or three cells that share as many digits, with the units they can clear."""

    cells: tuple[int, ...]
    digits: tuple[int, ...]
    units: tuple[int, ...]
    targets: tuple[int, ...]

    @property
    def title(self) -> str:
        """Say exactly which digits would be cleared and from where."""
        *first, last = map(str, self.digits)
        places: str = " and ".join(unit_name(unit) for unit in self.units)
        return f"Clear {', '.join(first)} and {last} from the rest of {places}"


def locked_sets(game: Game, index: int) -> list[LockedSet]:
    """Find pairs and triples containing a cell that still have marks to clear.

    Only marks that list what a cell can be form a set, so corner marks never do. The
    marks are taken at face value, without consulting the solution.
    """
    notes: list[set[int]] = [
        set() if value else marks for value, marks in zip(game.values, game.notes, strict=True)
    ]
    if not game.shows_notes or not game.can_edit_board or not 2 <= len(notes[index]) <= 3:
        return []
    found: dict[tuple[int, ...], tuple[set[int], list[int], set[int]]] = {}
    for unit_index, unit in enumerate(UNITS):
        if index not in unit:
            continue
        others: list[int] = [cell for cell in unit if cell != index and 2 <= len(notes[cell]) <= 3]
        for size in (2, 3):
            for partners in combinations(others, size - 1):
                cells: tuple[int, ...] = tuple(sorted((index, *partners)))
                digits: set[int] = set().union(*(notes[cell] for cell in cells))
                if len(digits) != size or (size == 3 and contains_pair(notes, cells)):
                    continue
                rest: list[int] = [cell for cell in unit if cell not in cells]
                if any(notes[cell] and notes[cell] <= digits for cell in rest):
                    # Too many cells want these digits, so the marks contradict themselves.
                    continue
                targets: set[int] = {
                    cell
                    for cell in rest
                    if not game.values[cell] and game.cell_marks(cell) & digits
                }
                if targets:
                    _, units, cleared = found.setdefault(cells, (digits, [], set()))
                    units.append(unit_index)
                    cleared |= targets
    return [
        LockedSet(cells, tuple(sorted(digits)), tuple(units), tuple(sorted(targets)))
        for cells, (digits, units, targets) in found.items()
    ]


def contains_pair(notes: list[set[int]], cells: tuple[int, ...]) -> bool:
    """Report whether two of the cells already form a pair, which says more than a triple."""
    return any(
        len(notes[first]) == 2 and notes[first] == notes[second]
        for first, second in combinations(cells, 2)
    )
