# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Shared corner-mark positions, so a digit sits in the same place in every cell.

A slot numbers a position in reading order. Digits that share a cell need slots that rise with
the digit, and digits that never meet may share one. Six slots suit most boards. When six cannot
keep every cell in order, each digit takes its own of nine closer slots instead.
"""

from collections.abc import Collection, Iterable

# Slot for each digit from 1 to 9.
Slots = tuple[int, ...]

SHARED_SLOTS: int = 6
# Starting slots, spread out so that the first conflicts are few.
STARTING_SLOTS: Slots = (0, 1, 2, 2, 3, 3, 4, 5, 5)
OWN_SLOTS: Slots = tuple(range(9))


def uses_own_slots(slots: Slots) -> bool:
    """Report whether every digit has its own slot rather than one of the shared six."""
    return max(slots) >= SHARED_SLOTS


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
    if uses_own_slots(slots):
        # Wait for a spare slot before returning, so that one mark cannot flip the board back.
        if needed >= SHARED_SLOTS:
            return slots
        slots = STARTING_SLOTS
    if in_order(slots, smaller):
        return slots
    if needed > SHARED_SLOTS:
        return OWN_SLOTS
    return _fewest_moves(cells, slots, smaller, first)


def _fewest_moves(
    cells: Collection[Collection[int]],
    slots: Slots,
    smaller: dict[int, set[int]],
    first: dict[int, int],
) -> Slots:
    """Search the shared slots for an order that moves the fewest marks, then stays spread."""
    digits: list[int] = sorted(smaller)
    last: dict[int, int] = {}
    for digit in reversed(digits):
        last[digit] = min(
            (last[other] - 1 for other in last if digit in smaller[other]),
            default=SHARED_SLOTS - 1,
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
                drift + abs(slot - STARTING_SLOTS[digit - 1]),
            )

    place(0, 0, 0)
    return tuple(result)
