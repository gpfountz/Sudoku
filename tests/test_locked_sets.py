# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Recognizing pairs and triples in the player's marks and clearing around them."""

import pytest

from sudoku.locked_sets import LockedSet, locked_sets
from sudoku.model import Game


def mark(game: Game, marks: dict[int, str]) -> None:
    """Write center or grid marks, given as digit strings by cell."""
    for cell, digits in marks.items():
        game.notes[cell] = set(map(int, digits))


@pytest.mark.parametrize("style", ["Fixed Grid", "Center", "Combined"])
def test_pair_in_a_row_clears_only_that_row(game: Game, style: str) -> None:
    """A pair in different boxes names its row and leaves both boxes alone."""
    game.mark_style = style
    mark(game, {63: "47", 67: "47", 70: "457", 72: "49", 76: "47"})
    game.notes[76] = {4, 8}
    (found,) = locked_sets(game, 63)
    assert found == LockedSet((63, 67), (4, 7), (7,), (70,))
    assert found.title == "Clear 4 and 7 from the rest of row 8"
    assert locked_sets(game, 67) == [found]
    assert game.clear_marks(found.targets, found.digits)
    assert game.notes[70] == {5} and game.notes[72] == {4, 9}
    assert len(game.undo_stack) == 1 and not locked_sets(game, 63)


def test_shared_row_and_box_are_one_command(game: Game) -> None:
    """Both units are named when both have marks to clear, and only useful units are."""
    mark(game, {3: "47", 4: "47", 8: "45", 13: "79"})
    (found,) = locked_sets(game, 3)
    assert found.title == "Clear 4 and 7 from the rest of row 1 and box 2"
    assert found.targets == (8, 13)
    mark(game, {13: "9"})
    assert locked_sets(game, 3)[0].title == "Clear 4 and 7 from the rest of row 1"


def test_different_partners_get_separate_commands(game: Game) -> None:
    """One cell paired along its row and its column lists a command for each."""
    mark(game, {30: "47", 35: "47", 31: "48", 66: "47", 39: "67"})
    assert [found.title for found in locked_sets(game, 30)] == [
        "Clear 4 and 7 from the rest of row 4",
        "Clear 4 and 7 from the rest of column 4",
    ]


def test_triple_needs_three_digits_between_three_cells(game: Game) -> None:
    """Partial triples count, but a pair inside three cells is offered as the pair."""
    mark(game, {27: "47", 30: "49", 34: "79", 35: "1479"})
    for cell in (27, 30, 34):
        (found,) = locked_sets(game, cell)
        assert found.title == "Clear 4, 7 and 9 from the rest of row 4"
        assert found.targets == (35,)
    mark(game, {30: "47"})
    assert [found.digits for found in locked_sets(game, 27)] == [(4, 7)]


def test_no_command_without_a_usable_set(game: Game) -> None:
    """Corner marks, lone cells, contradictions, and finished clearing offer nothing."""
    mark(game, {30: "47", 35: "47"})
    assert not locked_sets(game, 30)
    mark(game, {31: "48"})
    assert locked_sets(game, 30)
    assert not locked_sets(game, 31)
    mark(game, {32: "4"})
    assert not locked_sets(game, 30)
    mark(game, {32: ""})
    game.mark_style = "Corner"
    assert not locked_sets(game, 30)
    game.mark_style = "Combined"
    game.notes[30], game.corners[30] = set(), {4, 7}
    assert not locked_sets(game, 30) and not locked_sets(game, 35)


def test_clearing_reaches_corner_marks(game: Game) -> None:
    """Corner marks are cleared elsewhere, and where they repeat the pair's own digits."""
    game.mark_style = "Combined"
    mark(game, {30: "47", 35: "47"})
    game.corners[30] = {3, 4}
    game.corners[32] = {4, 6}
    (found,) = locked_sets(game, 30)
    assert found.targets == (32,) and found.repeats == (30,)
    assert found.title == ("Clear 4 and 7 from the rest of row 4 and from this pair’s corner marks")
    assert game.clear_marks(found.targets, found.digits, found.repeats)
    assert game.corners[32] == {6} and game.corners[30] == {3}
    assert game.notes[30] == game.notes[35] == {4, 7}
    assert game.undo() and game.corners[32] == {4, 6} and game.corners[30] == {3, 4}


@pytest.mark.parametrize(
    ("marks", "title"),
    [
        ({30: "58", 35: "58"}, "Clear corner marks 5 and 8 from this pair"),
        ({30: "58", 33: "59", 35: "89"}, "Clear corner marks 5, 8 and 9 from this triple"),
    ],
)
def test_repeated_corner_marks_are_enough(game: Game, marks: dict[int, str], title: str) -> None:
    """The command appears when only the set's own corner marks can go, if they are shown."""
    game.mark_style = "Combined"
    mark(game, marks)
    game.corners[30] = {5, 8}
    game.corners[35] = {8}
    for cell in marks:
        assert [found.title for found in locked_sets(game, cell)] == [title]
    (found,) = locked_sets(game, 30)
    assert game.clear_marks(found.targets, found.digits, found.repeats)
    assert not game.corners[30] and not game.corners[35]
    assert all(game.notes[cell] == set(map(int, digits)) for cell, digits in marks.items())
    assert not locked_sets(game, 30)
    assert game.undo()
    game.mark_style = "Center"
    assert not locked_sets(game, 30)
