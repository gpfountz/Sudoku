# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Corner marks line up across cells, stay in number order, and move only when they must."""

import random
from collections.abc import Iterator

import pytest

from sudoku.corner_slots import (
    LAYOUTS,
    STARTING_SLOTS,
    Slots,
    align_slots,
    in_order,
    slot_count,
    smaller_neighbors,
)
from sudoku.model import Game, Puzzle
from sudoku.storage import game_data, game_from_data


@pytest.fixture
def game() -> Game:
    """Create an empty board in the Corner style."""
    solution: tuple[int, ...] = tuple(
        (r * 3 + r // 3 + c) % 9 + 1 for r in range(9) for c in range(9)
    )
    return Game(Puzzle("slots-test", (0,) * 81, solution, 1.0, "Easy"), mark_style="Corner")


def marks_moved(cells: list[set[int]], before: Slots, after: Slots) -> int:
    """Count the marks that two sets of slots draw in different places."""
    return sum(before[digit - 1] != after[digit - 1] for cell in cells for digit in cell)


def test_marks_stay_put_until_a_cell_would_read_out_of_order() -> None:
    """Digits may share a slot until they meet; then the less common digit moves."""
    assert STARTING_SLOTS[3 - 1] == STARTING_SLOTS[4 - 1]
    cells: list[set[int]] = [{3}, {3, 7}, {4}]
    assert align_slots(cells, STARTING_SLOTS) == STARTING_SLOTS
    cells.append({3, 4})
    cells.append({3})
    aligned: Slots = align_slots(cells, STARTING_SLOTS)
    assert aligned[3 - 1] == STARTING_SLOTS[3 - 1]
    assert aligned[4 - 1] > aligned[3 - 1]
    assert align_slots(cells[:3], aligned) == aligned


def every_order(
    digits: list[int], smaller: dict[int, set[int]], count: int
) -> Iterator[dict[int, int]]:
    """List every way to give the digits slots that keep each cell in order."""
    if not digits:
        yield {}
        return
    *rest, digit = digits
    for choice in every_order(rest, smaller, count):
        for slot in range(1 + max((choice[other] for other in smaller[digit]), default=-1), count):
            yield {**choice, digit: slot}


@pytest.mark.parametrize("count", [6, 8])
def test_repairs_move_the_fewest_marks(count: int) -> None:
    """Compare random small boards with an exhaustive search over the layout's slots."""
    source: random.Random = random.Random(4)
    for _ in range(40):
        digits: list[int] = sorted(source.sample(range(1, 9), 4))
        cells: list[set[int]] = [set(source.sample(digits, source.randint(1, 3))) for _ in range(5)]
        if count == 8:
            # Seven digits in order keep the board in the eight-slot layout.
            cells += [set(pair) for pair in ((1, 2), (2, 3), (3, 5), (5, 6), (6, 7), (7, 9))]
        slots: Slots = (*(source.randrange(count) for _ in range(8)), count - 1)
        smaller: dict[int, set[int]] = smaller_neighbors(cells)
        aligned: Slots = align_slots(cells, slots)
        assert in_order(aligned, smaller) and slot_count(aligned) == count
        fewest: int = 99
        marked: list[int] = sorted(smaller)
        for choice in every_order(marked, smaller, count):
            trial: list[int] = list(slots)
            for digit, slot in choice.items():
                trial[digit - 1] = slot
            fewest = min(fewest, marks_moved(cells, slots, tuple(trial)))
        assert marks_moved(cells, slots, aligned) == fewest


@pytest.mark.parametrize(("digits", "count"), [(6, 6), (7, 8), (8, 8), (9, 9)])
def test_rows_grow_only_as_far_as_order_requires(digits: int, count: int) -> None:
    """A chain of digits that must all differ uses the widest spacing that holds it."""
    chain: list[set[int]] = [{digit, digit + 1} for digit in range(1, digits)]
    aligned: Slots = align_slots(chain, STARTING_SLOTS)
    assert slot_count(aligned) == count and in_order(aligned, smaller_neighbors(chain))
    for larger in (8, 9):
        # Returning to six slots waits for a spare one; nine slots never outlast their need.
        again: Slots = align_slots(chain, LAYOUTS[larger])
        assert slot_count(again) == max(count, 8)
    assert slot_count(align_slots(chain[:4], aligned)) == 6
    assert align_slots([set(), set()], aligned) == STARTING_SLOTS


def test_eight_digits_use_two_rows_of_four() -> None:
    """A board with no 8 puts 1 to 4 above 5, 6, 7, and 9, whichever layout it had before."""
    pairs: list[set[int]] = [{1, 2}, {2, 3}, {3, 4}, {4, 5}, {5, 6}, {6, 7}, {7, 9}]
    for slots in LAYOUTS.values():
        aligned: Slots = align_slots(pairs, slots)
        assert [aligned[digit - 1] for digit in (1, 2, 3, 4, 5, 6, 7, 9)] == list(range(8))


def test_marking_realigns_and_undo_restores_positions(game: Game) -> None:
    """A mark that forces a move takes the old positions back with it when undone or redone."""
    game.mark(0, 3)
    game.mark(1, 4)
    assert game.corner_slots == STARTING_SLOTS
    game.mark(0, 4)
    moved: Slots = game.corner_slots
    assert moved[2] < moved[3]
    assert game.undo() and game.corner_slots == STARTING_SLOTS
    assert game.redo() and game.corner_slots == moved


def test_painting_keeps_every_cell_in_order(game: Game) -> None:
    """Positions follow each step of a stroke, which undoes as a whole."""
    game.mark(0, 3)
    game.begin_gesture()
    for index in range(3):
        game.mark(index, 4, "add")
        assert in_order(game.corner_slots, smaller_neighbors(game.corners))
    game.end_gesture()
    assert game.undo() and game.corner_slots == STARTING_SLOTS


def test_filling_and_clearing_switch_layouts(game: Game) -> None:
    """Full corner lists use nine slots, and a cleared board starts over."""
    game.fill_candidates()
    assert game.corner_slots == LAYOUTS[9]
    game.undo()
    assert game.corner_slots == STARTING_SLOTS


def test_positions_survive_saving_and_older_saves_align(game: Game) -> None:
    """Saved positions return; saves without them are put in order, and bad ones are refused."""
    for index, digit in ((0, 4), (1, 4), (2, 3), (2, 4)):
        game.mark(index, digit)
    data = game_data(game)
    assert game_from_data(data, game.puzzle).corner_slots == game.corner_slots
    for snapshot in (data["board"], *data["undo"]):
        snapshot.pop("corner_slots", None)
    older: Game = game_from_data(data, game.puzzle)
    assert in_order(older.corner_slots, smaller_neighbors(older.corners))
    for bad in ([0] * 8, [0] * 8 + [9], [True] * 9, "012345678"):
        data["board"]["corner_slots"] = bad
        with pytest.raises(ValueError, match="corner mark positions"):
            game_from_data(data, game.puzzle)
