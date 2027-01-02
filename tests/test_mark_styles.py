# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Corner, Center, and Combined marks through entry, play, hints, and saving."""

import pytest

from sudoku.corner_slots import STARTING_SLOTS, align_slots
from sudoku.hints import candidate_review
from sudoku.mark_layout import (
    FOUR_HIGHLIGHT,
    MARK_SIZE,
    PITCH,
    TIGHT_HIGHLIGHT,
    MarkSpot,
    center_spots,
    corner_spots,
)
from sudoku.model import MARK_STYLES, Game, Preferences, Puzzle, Snapshot
from sudoku.storage import game_data, game_from_data


def lone_cell_spots(count: int, centers: int = 0) -> list[MarkSpot]:
    """Place the corner marks 1 to ``count`` of a cell that no other cell constrains."""
    digits: set[int] = set(range(1, count + 1))
    return corner_spots(digits, align_slots([digits], STARTING_SLOTS), centers)


def with_blanks(game: Game, blanks: set[int], style: str) -> Game:
    """Blank chosen cells of the solved fixture and play it in one mark style."""
    solution: tuple[int, ...] = game.puzzle.solution
    givens: tuple[int, ...] = tuple(
        0 if index in blanks else digit for index, digit in enumerate(solution)
    )
    return Game(Puzzle("marks-test", givens, solution, 1.0, "Easy"), mark_style=style)


@pytest.mark.parametrize(
    ("style", "corner_entry", "corner"),
    [
        ("Fixed Grid", True, False),
        ("Corner", False, True),
        ("Center", True, False),
        ("Combined", False, False),
        ("Combined", True, True),
    ],
)
def test_entry_edits_the_displayed_or_chosen_marks(
    game: Game, style: str, corner_entry: bool, corner: bool
) -> None:
    """Each style routes marks to one list, and only Combined follows the entry choice."""
    game.mark_style = style
    game.corner_entry = corner_entry
    assert game.candidate_stroke_operation(1, 4) == "add"
    assert game.mark(1, 4)
    assert (game.corners[1], game.notes[1]) == (({4}, set()) if corner else (set(), {4}))
    assert game.candidate_stroke_operation(1, 4) == "remove"
    assert game.undo()
    assert not game.corners[1] and not game.notes[1]


@pytest.mark.parametrize("corner_entry", [False, True])
def test_combined_dims_only_the_type_not_being_entered(game: Game, corner_entry: bool) -> None:
    """Combined dims the other type in every entry mode, and other styles dim nothing."""
    game.corner_entry = corner_entry
    for style in ("Combined", "Fixed Grid", "Corner", "Center"):
        game.mark_style = style
        for game.note_mode, game.color_mode in (
            (False, False),
            (True, False),
            (False, True),
            (True, True),
        ):
            assert game.dims_marks(not corner_entry) == (style == "Combined")
            assert not game.dims_marks(corner_entry)


@pytest.mark.parametrize("fill", ["Corner", "Center"])
def test_combined_enters_the_fill_type_until_one_is_picked(game: Game, fill: str) -> None:
    """A new game follows the setting, across saving, and a pick overrides it from then on."""
    game.mark_style = "Combined"
    game.combined_fill = fill
    assert game.enters_corners == (fill == "Corner")
    assert game.dims_marks(fill == "Center") and not game.dims_marks(fill == "Corner")
    restored: Game = game_from_data(game_data(game), game.puzzle)
    assert restored.corner_entry is None
    for picked in (True, False):
        game.corner_entry = picked
        assert game.enters_corners == picked
        assert game_from_data(game_data(game), game.puzzle).corner_entry is picked


def test_spots_know_their_type() -> None:
    """Every corner spot is labeled as one, in both corner layouts, and no center spot is."""
    for count in range(1, 10):
        digits: range = range(1, count + 1)
        assert all(spot.corner for spot in lone_cell_spots(count))
        assert not any(spot.corner for spot in center_spots(digits))


def test_answers_clean_both_types_and_undo_restores_them(game: Game) -> None:
    """Placing a digit clears its cell and peers in both lists, including hidden marks."""
    game.mark(1, 3, corner=True)
    game.mark(2, 2, corner=True)
    game.mark(2, 2, corner=False)
    game.mark(40, 2, corner=True)
    before: Snapshot = game.snapshot()
    assert game.set_value(1, 2)
    assert not game.corners[1] and not game.corners[2] and not game.notes[2]
    assert game.corners[40] == {2}
    assert game.undo() and game.snapshot() == before
    assert game.redo() and not game.corners[2]


def test_erase_leaves_hidden_marks_alone(game: Game) -> None:
    """Erasing removes only what the current style shows, and both types in Combined."""
    game.mark(1, 4, corner=True)
    assert not game.clear(1)
    game.mark(1, 7, corner=False)
    assert game.clear(1)
    assert game.corners[1] == {4}
    game.mark_style = "Combined"
    game.mark(1, 7, corner=False)
    assert game.clear(1)
    assert not game.corners[1] and not game.notes[1]


@pytest.mark.parametrize("style", MARK_STYLES)
@pytest.mark.parametrize("choice", ["Center", "Corner"])
def test_fill_replaces_one_type(game: Game, style: str, choice: str) -> None:
    """Only Combined follows the fill setting, and the other type is untouched."""
    game.mark_style = style
    game.corners[5] = {9}
    game.notes[5] = {8}
    assert game.fill_candidates(choice)
    fills_corners: bool = style == "Corner" or (style, choice) == ("Combined", "Corner")
    filled, other = (game.corners, game.notes) if fills_corners else (game.notes, game.corners)
    assert len(filled[5]) == 8
    assert other[5] == ({8} if fills_corners else {9})


@pytest.mark.parametrize(
    ("style", "fills"), [("Corner", 1), ("Combined", 2), ("Center", 1), ("Fixed Grid", 1)]
)
def test_auto_complete_uses_every_displayed_mark(game: Game, style: str, fills: int) -> None:
    """Combined joins corner and center marks; hidden marks never count."""
    play: Game = with_blanks(game, {0, 40}, style)
    play.corners[0] = {play.puzzle.solution[0]}
    play.notes[40] = {play.puzzle.solution[40]}
    assert play.auto_complete_singles() == fills


@pytest.mark.parametrize("style", ["Corner", "Combined"])
def test_lone_corner_mark_is_not_a_single(game: Game, style: str) -> None:
    """One corner mark fills nothing while the cell or box has other legal choices."""
    game.mark_style = style
    for digit in range(2, 10):
        game.corners[1] = {digit}
        assert not game.pencil_mark_placements()


def test_candidate_review_does_not_treat_corners_as_complete(game: Game) -> None:
    """A corner mark may omit the answer, but a conflicting one is still reported."""
    wrong: int = next(d for d in range(2, 10) if d != game.puzzle.solution[1])
    game.corners[1] = {wrong}
    for style in ("Corner", "Combined"):
        game.mark_style = style
        assert candidate_review(game) is None
    game.notes[1] = {wrong}
    review = candidate_review(game)
    assert review is not None and review.placements == ((1, game.puzzle.solution[1]),)
    game.mark_style = "Corner"
    game.corners[1] = {1}
    review = candidate_review(game)
    assert review is not None and review.eliminations == ((1, 1),)
    assert game.eliminate(review.eliminations)
    assert not game.corners[1]
    game.mark_style = "Fixed Grid"
    game.corners[1] = {1}
    game.notes[1].clear()
    assert candidate_review(game) is None


def test_corner_marks_survive_saving_and_old_saves_load(game: Game) -> None:
    """Corner marks and history round-trip; boards without them keep the earlier layout."""
    game.mark(1, 4)
    data = game_data(game)
    assert "corners" not in data["board"]
    del data["corner_entry"]
    assert game_from_data(data, game.puzzle).snapshot() == game.snapshot()
    game.mark(1, 7, corner=True)
    game.corner_entry = True
    game.undo()
    restored: Game = game_from_data(game_data(game), game.puzzle)
    assert restored.corner_entry
    assert restored.redo() and restored.corners[1] == {7} and restored.notes[1] == {4}


def test_mark_preferences_validate() -> None:
    """Known choices load and unknown values fall back to the unchanged grid."""
    assert Preferences.from_dict({}).mark_style == "Fixed Grid"
    loaded: Preferences = Preferences.from_dict(
        {"mark_style": "Combined", "combined_fill": "Corner"}
    )
    assert (loaded.mark_style, loaded.combined_fill) == ("Combined", "Corner")
    assert Preferences.from_dict({"mark_style": "Other"}).mark_style == "Fixed Grid"


def test_corner_marks_read_in_order() -> None:
    """Corner digits run left to right along the top edge, then the bottom edge."""
    for count in range(1, 10):
        spots: list[MarkSpot] = lone_cell_spots(count)
        assert spots == sorted(spots, key=lambda spot: (spot.y, spot.x))
        assert [spot.digit for spot in spots] == list(range(1, count + 1))


def test_short_center_lists_leave_room_for_a_highlight() -> None:
    """Two or three center marks sit farther apart than longer lists."""
    gaps: dict[int, float] = {
        count: center_spots(range(1, count + 1))[1].x - center_spots(range(1, count + 1))[0].x
        for count in (2, 3, 4, 5)
    }
    assert gaps[2] == pytest.approx(gaps[3]) == pytest.approx(0.27)
    assert gaps[4] == pytest.approx(gaps[5]) == pytest.approx(PITCH)


def test_closer_rows_narrow_their_highlights() -> None:
    """Highlights narrow in long center lists and closer corner rows, least in rows of four."""
    for count in range(1, 10):
        digits: range = range(1, count + 1)
        center: float | None = TIGHT_HIGHLIGHT if count > 3 else None
        assert {spot.highlight for spot in center_spots(digits)} == {center}
        corners: list[float | None] = [spot.highlight for spot in lone_cell_spots(count)]
        if count == 9:
            assert corners == [TIGHT_HIGHLIGHT] * 5 + [FOUR_HIGHLIGHT] * 4
        else:
            assert set(corners) == {FOUR_HIGHLIGHT if count > 6 else None}


def test_corner_marks_move_out_only_for_two_center_lines() -> None:
    """Corner marks keep the grid's edge spacing until the center needs a second line."""
    for centers in range(10):
        spots: list[MarkSpot] = corner_spots(
            {1, 3, 6, 9}, (0, 1, 2, 2, 3, 3, 4, 5, 5), centers, (0.22, 0.21)
        )
        assert all(min(spot.x, 1 - spot.x) == pytest.approx(0.22) for spot in spots)
        expected: float = 0.21 if centers <= 5 else 0.135
        assert all(min(spot.y, 1 - spot.y) == pytest.approx(expected) for spot in spots)


def test_long_center_lists_use_two_balanced_lines() -> None:
    """Five center marks share one line; more split evenly, wherever corner marks are."""
    for count in range(1, 10):
        rows: list[float] = [spot.y for spot in center_spots(range(1, count + 1))]
        if count <= 5:
            assert set(rows) == {0.5}
        else:
            top, bottom = rows.count(min(rows)), rows.count(max(rows))
            assert top + bottom == count and 0 <= top - bottom <= 1
            assert min(rows) + max(rows) == pytest.approx(1)


def test_marks_never_overlap_or_leave_the_cell() -> None:
    """Every mix of corner and center counts keeps its digits apart and inside the cell."""
    for corners in range(10):
        for centers in range(10):
            spots: list[MarkSpot] = lone_cell_spots(corners, centers) + center_spots(
                range(1, centers + 1)
            )
            assert len(spots) == corners + centers
            for position, spot in enumerate(spots):
                half: float = PITCH / 2
                # Digit ink is about three quarters of the font size tall.
                tall: float = MARK_SIZE * 0.375
                assert half <= spot.x <= 1 - half and tall <= spot.y <= 1 - tall
                for other in spots[:position]:
                    assert (
                        abs(spot.x - other.x) >= PITCH - 1e-9
                        or abs(spot.y - other.y) >= 2 * tall - 1e-9
                    )
