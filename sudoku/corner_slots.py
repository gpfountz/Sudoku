# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Shared corner-mark positions, so a digit sits in the same place in every cell.

A slot numbers a position in reading order. Digits that share a cell need slots that rise with
the digit, and digits that never meet may share one. Six slots suit most boards. When six cannot
keep every cell in order, the board uses eight closer slots, and nine only when eight cannot.
"""

from collections.abc import Collection, Iterable

# Slot for each digit from 1 to 9.
Slots = tuple[int, ...]

# The starting slots for each number of slots, spread out so that the first conflicts are few.
# The largest digit never has to leave the last slot, so the slots alone tell which layout is used.
LAYOUTS: dict[int, Slots] = {
    6: (0, 1, 2, 2, 3, 3, 4, 5, 5),
    8: (0, 1, 2, 3, 4, 5, 6, 7, 7),
    9: (0, 1, 2, 3, 4, 5, 6, 7, 8),
}
STARTING_SLOTS: Slots = LAYOUTS[6]


def slot_count(slots: Slots) -> int:
    """Return how many slots the board's layout has."""
    return next(count for count in LAYOUTS if count > max(slots))


def smaller_neighbors(cells: Iterable[Collection[int]]) -> dict[int, set[int]]:
    """Map each marked digit to the smaller digits that share a cell with it."""
    result: dict[int, set[int]] = {}
    for cell in {frozenset(cell) for cell in cells}:
        for digit in cell:
            result.setdefault(digit, set()).update(other for other in cell if other < digit)
    return result


def in_order(slots: Slots, smaller: dict[int, set[int]]) -> bool:
    """Check that the marks of every cell read in number order."""
    return all(
        slots[other - 1] < slots[digit - 1] for digit, others in smaller.items() for other in others
    )


def align_slots(cells: Collection[Collection[int]], slots: Slots) -> Slots:
    """Keep the slots while every cell stays in order; otherwise move the fewest marks."""
    smaller: dict[int, set[int]] = smaller_neighbors(cells)
    if not smaller:
        return STARTING_SLOTS
    digits: list[int] = sorted(smaller)
    first: dict[int, int] = {}
    for digit in digits:
        first[digit] = 1 + max((first[other] for other in smaller[digit]), default=-1)
    needed: int = 1 + max(first.values())
    current: int = slot_count(slots)
    count: int = next(count for count in LAYOUTS if count >= needed)
    if count < current and needed == 6:
        # Wait for a spare slot before returning to six, so that one mark cannot flip the board.
        count = 8
    if count != current:
        slots = LAYOUTS[count]
    if in_order(slots, smaller):
        return slots
    return _fewest_moves(cells, slots, smaller, first)


def _fewest_moves(
    cells: Collection[Collection[int]],
    slots: Slots,
    smaller: dict[int, set[int]],
    first: dict[int, int],
) -> Slots:
    """Search the layout's slots for an order that moves the fewest marks, then stays spread."""
    count: int = slot_count(slots)
    start: Slots = LAYOUTS[count]
    digits: list[int] = sorted(smaller)
    last: dict[int, int] = {}
    for digit in reversed(digits):
        last[digit] = min(
            (last[other] - 1 for other in last if digit in smaller[other]),
            default=count - 1,
        )
    marks: dict[int, int] = {digit: sum(digit in cell for cell in cells) for digit in digits}
    best: tuple[int, int] = (sum(marks.values()) + 1, 0)
    result: list[int] = list(slots)
    trial: list[int] = list(slots)

    def place(position: int, moved: int, drift: int) -> None:
        """Try every slot for the next digit, dropping choices that cannot improve."""
        nonlocal best, result
        if (moved, drift) >= best:
            return
        if position == len(digits):
            best, result = (moved, drift), list(trial)
            return
        digit: int = digits[position]
        low: int = max((trial[other - 1] + 1 for other in smaller[digit]), default=first[digit])
        current: int = slots[digit - 1]
        for slot in sorted(range(low, last[digit] + 1), key=lambda slot: slot != current):
            trial[digit - 1] = slot
            place(
                position + 1,
                moved + marks[digit] * (slot != current),
                drift + abs(slot - start[digit - 1]),
            )

    place(0, 0, 0)
    return tuple(result)
