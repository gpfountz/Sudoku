# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Behavioral checks for reversible entry, checking, and candidate maintenance."""

import pytest

from sudoku.catalog import Catalog
from sudoku.engine import BOXES, COLUMNS, ROWS, UNITS, candidates, conflicts, solve
from sudoku.model import Game, Preferences, Puzzle, Snapshot


def game_with_blanks(game: Game, blanks: set[int]) -> Game:
    """Create a nearly completed fixture with editable cells at the requested indexes."""
    solution: tuple[int, ...] = game.puzzle.solution
    givens: list[int] = list(solution)
    for index in blanks:
        givens[index] = 0
    return Game(Puzzle("singles-test", tuple(givens), solution, 1.0, "Easy"))


@pytest.mark.parametrize("digit", range(10))
def test_solution_checking_blocks_changes_to_correct_answers(game: Game, digit: int) -> None:
    """Rejected edits preserve notes, eliminations, history, and mistake tracking."""
    game.set_value(7, 8)
    game.mark(8, 3)
    game.undo()
    game.excluded[8] = {3}
    before: Snapshot = game.snapshot()
    history: list[Snapshot] = list(game.undo_stack)
    redo: list[Snapshot] = list(game.redo_stack)
    assert not game.can_edit_answer(7, "Against Solution")
    assert not game.set_value(7, digit, error_check="Against Solution")
    assert not game.clear(7, error_check="Against Solution")
    assert game.snapshot() == before
    assert game.undo_stack == history
    assert game.redo_stack == redo
    assert not game.incorrect_entries


def test_solution_protection_allows_corrections_and_explicit_undo(game: Game) -> None:
    """Empty and incorrect cells stay editable, with reversible correct placements."""
    assert game.can_edit_answer(7, "Against Solution")
    assert game.set_value(7, 3, error_check="Against Solution")
    assert game.clear(7, error_check="Against Solution")
    assert game.set_value(7, 3, error_check="Against Solution")
    assert game.set_value(7, 8, error_check="Against Solution")
    assert not game.can_edit_answer(7, "Against Solution")
    assert game.undo()
    assert game.values[7] == 3
    assert game.redo()
    assert game.values[7] == 8
    game.active_color = 2
    assert game.paint_color(7)
    assert game.values[7] == 8
    assert game.colors[7] == 2


@pytest.mark.parametrize("error_check", ["Off", "Rule Conflicts"])
def test_leaving_solution_checking_allows_answer_edits(game: Game, error_check: str) -> None:
    """The current setting determines protection without storing permanent cell locks."""
    game.set_value(7, 8, error_check="Against Solution")
    assert game.can_edit_answer(7, error_check)
    assert game.set_value(7, 3, error_check=error_check)
    game.set_value(7, 8)
    assert game.clear(7, error_check=error_check)


def test_givens_and_filled_cells_are_protected(game: Game) -> None:
    """Never modify givens or add pencil marks inside filled cells."""
    assert not game.set_value(0, 8)
    assert not game.clear(0)
    assert not game.mark(0, 3)
    game.set_value(1, 2)
    assert not game.mark(1, 3)


def test_answer_cleanup_is_atomic_and_reversible(game: Game) -> None:
    """Undo restores every peer note removed by one answer placement."""
    game.mark(2, 2)
    game.mark(10, 2)
    game.mark(80, 2)
    before: Snapshot = game.snapshot()
    assert game.set_value(1, 2)
    assert 2 not in game.notes[2] and 2 not in game.notes[10]
    assert 2 in game.notes[80]
    assert game.undo()
    assert game.snapshot() == before
    assert game.redo()
    assert game.values[1] == 2


def test_cleanup_can_be_disabled(game: Game) -> None:
    """Keep manually maintained peer notes when cleanup is off."""
    game.mark(2, 2)
    game.set_value(1, 2, cleanup=False)
    assert game.notes[2] == {2}


def test_painting_is_idempotent_and_one_undo_action(game: Game) -> None:
    """A gesture visiting a cell repeatedly adds a note only once."""
    game.begin_gesture()
    for index in (0, 1, 2, 2, 3):
        game.mark(index, 5, "add")
    assert game.end_gesture()
    assert len(game.undo_stack) == 1
    assert game.notes[1:4] == [{5}, {5}, {5}]
    assert not game.notes[0]
    game.undo()
    assert not any(game.notes)
    game.redo()
    game.begin_gesture()
    for index in (1, 2, 3):
        game.mark(index, 5, "remove")
    game.end_gesture()
    assert not any(game.notes)
    game.undo()
    assert game.notes[1:4] == [{5}, {5}, {5}]


def test_color_strokes_include_givens_and_undo_together(game: Game) -> None:
    """Color and clear strokes work on every cell and remain reversible."""
    game.active_color = 3
    assert game.color_stroke_operation(0) == "add"
    game.begin_gesture()
    for index in (0, 1, 2, 2):
        game.paint_color(index, "add")
    assert game.end_gesture()
    assert game.colors[:3] == [3, 3, 3]
    assert len(game.undo_stack) == 1
    assert game.color_stroke_operation(0) == "remove"
    game.active_color = 9
    assert game.color_stroke_operation(1) == "remove"
    assert game.paint_color(1)
    assert game.colors[1] == 0
    assert game.undo()
    assert game.colors[:3] == [3, 3, 3]
    assert game.undo()
    assert game.colors[:3] == [0, 0, 0]
    assert game.redo()
    assert game.colors[:3] == [3, 3, 3]


def test_clear_all_colors_is_one_reversible_edit(game: Game) -> None:
    """A confirmed board-wide clear preserves other content and one undo step."""
    game.active_color = 4
    game.paint_color(0)
    game.paint_color(1)
    before: Snapshot = game.snapshot()
    history_length: int = len(game.undo_stack)
    assert game.clear_all_colors()
    assert not any(game.colors)
    assert len(game.undo_stack) == history_length + 1
    assert game.undo()
    assert game.snapshot() == before


def test_new_edit_clears_redo_but_navigation_does_not(game: Game) -> None:
    """Only changed board content invalidates redo history."""
    game.mark(1, 2)
    game.undo()
    game.move(1, 0)
    assert game.redo_stack
    game.mark(2, 3)
    assert not game.redo_stack


@pytest.mark.parametrize(
    "start,delta,expected",
    [(0, (-1, 0), 0), (8, (0, 1), 8), (80, (1, 0), 80), (9, (0, -1), 9), (40, (-1, 0), 31)],
)
def test_movement_clamps_without_wrapping(
    game: Game, start: int, delta: tuple[int, int], expected: int
) -> None:
    """Board navigation respects every edge."""
    game.selected = start
    assert game.move(*delta) == expected


def test_error_modes_distinguish_wrong_answers_from_conflicts(game: Game) -> None:
    """A legal-looking wrong answer is flagged only by solution checking."""
    game.set_value(1, 3)
    assert game.errors("Rule Conflicts") == set()
    assert game.errors("Against Solution") == {1}
    assert game.errors("Off") == set()
    game.set_value(2, 3)
    assert game.errors("Rule Conflicts") == {1, 2}


def test_fill_candidates_uses_entries_and_is_undoable(game: Game) -> None:
    """Fill derives legal options without consulting the stored answer."""
    game.mark(1, 8)
    before: Snapshot = game.snapshot()
    game.set_value(20, 4)
    game.fill_candidates()
    assert game.notes == candidates(game.values)
    assert 1 not in game.notes[1]
    assert len(game.notes[1]) > 1
    game.undo()
    game.undo()
    assert game.snapshot() == before


SINGLES_BLANKS: set[int] = {6, 10, 16, 20, 22, 37, 44, 54, 58, 63, 64, 66, 68, 72, 78}


def marked_game_with_blanks(game: Game, blanks: set[int]) -> Game:
    """Blank the requested cells and pencil in every legal candidate."""
    marked: Game = game_with_blanks(game, blanks)
    marked.notes = candidates(marked.values)
    return marked


def test_auto_complete_cascades_until_the_board_is_solved(game: Game) -> None:
    """Fill lone pencil marks until solved and retain one snapshot for the cascade."""
    singles_game: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    before: Snapshot = singles_game.snapshot()
    assert singles_game.auto_complete_singles() == len(SINGLES_BLANKS)
    assert singles_game.complete
    assert singles_game.undo_stack == [before]
    assert not singles_game.undo()


def test_auto_complete_does_nothing_without_pencil_marks(
    game: Game, isolated_catalog: Catalog
) -> None:
    """Computed candidates never drive Auto Complete, even when singles exist."""
    for board in (game_with_blanks(game, SINGLES_BLANKS), Game(isolated_catalog["Easy"][0])):
        assert board.forced_single_placements()
        before: Snapshot = board.snapshot()
        assert board.next_auto_complete() is None
        assert board.auto_complete_singles() == 0
        assert board.snapshot() == before
        assert not board.undo_stack


def test_next_auto_complete_places_one_cell_per_undo(game: Game) -> None:
    """Without a previous digit, the lowest qualifying cell comes first; one undo per cell."""
    slow: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    assert slow.next_auto_complete() == min(slow._auto_complete_placements().items())
    placement: tuple[int, int] | None = slow.next_auto_complete()
    assert placement is not None
    index, digit = placement
    before: Snapshot = slow.snapshot()
    assert slow.place_auto_complete(index, digit)
    assert slow.values[index] == digit == slow.puzzle.solution[index]
    assert slow.undo_stack == [before]
    assert not slow.place_auto_complete(index, digit)
    assert slow.undo()
    assert slow.snapshot() == before


def test_next_auto_complete_refuses_incorrect_answers(game: Game) -> None:
    """Animated runs, like fast mode, will not build on an incorrect answer."""
    wrong: Game = marked_game_with_blanks(game, {1, 2})
    wrong.values[1] = wrong.puzzle.solution[2]
    assert wrong.next_auto_complete() is None


def test_auto_complete_finishes_each_digit_before_the_next(game: Game) -> None:
    """Once a digit is placed, every remaining placement for it comes before other digits."""
    board: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    order: list[int] = []
    digit: int | None = None
    index: int | None = None
    while (placement := board.next_auto_complete(digit, index)) is not None:
        same: list[tuple[int, int]] = [
            item for item in board._auto_complete_placements().items() if item[1] == digit
        ]
        if same:
            assert placement[1] == digit
        index, digit = placement
        assert board.place_auto_complete(index, digit)
        order.append(digit)
    assert board.complete
    runs: list[int] = [d for i, d in enumerate(order) if i == 0 or order[i - 1] != d]
    assert len(runs) < len(order)

    fast: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    assert fast.auto_complete_singles() == len(SINGLES_BLANKS)
    assert fast.values == board.values


def test_next_auto_complete_prefers_the_nearest_cell_for_the_digit(game: Game) -> None:
    """Among cells for the same digit, the one closest to the selection is chosen."""
    digit: int = game.puzzle.solution[1]
    far: int = next(i for i in range(72, 81) if game.puzzle.solution[i] == digit)
    board: Game = marked_game_with_blanks(game, {1, far})
    assert board.next_auto_complete(digit, 80) == (far, digit)
    assert board.next_auto_complete(digit, 0) == (1, digit)


def test_auto_complete_reason_names_fully_pencilled_units(game: Game) -> None:
    """Highlight the cell plus each fully pencilled unit where its mark stands alone."""
    last: Game = marked_game_with_blanks(game, {0})
    reason: frozenset[int] = last.auto_complete_reason(0, last.puzzle.solution[0])
    assert reason == frozenset(ROWS[0]) | frozenset(COLUMNS[0]) | frozenset(BOXES[0])

    board: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    marks: list[set[int]] = board.pencil_marks()
    legal: list[set[int]] = board.logical_candidates()
    for index, digit in sorted(board._auto_complete_placements().items()):
        expected: set[int] = {index}
        for unit in (unit for unit in UNITS if index in unit):
            marked: list[int] = [cell for cell in unit if digit in marks[cell]]
            if marked == [index] and all(
                digit in marks[cell] for cell in unit if digit in legal[cell]
            ):
                expected |= set(unit)
        assert board.auto_complete_reason(index, digit) == expected

    open_board: Game = Game(game.puzzle)
    open_board.notes[2] = {open_board.puzzle.solution[2]}
    assert open_board.auto_complete_reason(2, open_board.puzzle.solution[2]) == frozenset({2})


def test_completed_board_rejects_edits_and_undo_redo(game: Game) -> None:
    """Keep a solved board and its saved edit history intact."""
    solved: Game = game_with_blanks(game, {1})
    solved.paint_color(1)
    before: Snapshot = solved.snapshot()
    assert solved.set_value(1, solved.puzzle.solution[1])
    solved.redo_stack.append(before)
    completed: Snapshot = solved.snapshot()
    undo: list[Snapshot] = list(solved.undo_stack)

    solved.begin_gesture()
    assert not solved.can_edit_answer(1)
    assert not solved.set_value(1, 9)
    assert not solved.clear(1)
    assert not solved.mark(1, 9)
    assert not solved.paint_color(1)
    assert not solved.clear_all_colors()
    assert not solved.fill_candidates()
    assert not solved.eliminate(((1, 9),))
    assert not solved.undo()
    assert not solved.redo()
    assert not solved.end_gesture()
    assert solved.snapshot() == completed
    assert solved.undo_stack == undo and solved.redo_stack == [before]


def test_auto_complete_fills_mark_alone_in_a_fully_pencilled_unit(game: Game) -> None:
    """Fill a digit marked in only one cell of a fully marked unit, despite other marks."""
    blanks: set[int] = {6, 12, 13, 19, 24, 25, 29, 39, 42, 51, 58, 60, 61, 62, 66, 72, 74, 76}
    board: Game = marked_game_with_blanks(game, blanks | {77, 80})
    assert board.notes[24] == board.logical_candidates()[24] == {4, 5}
    assert board.pencil_mark_placements()[24] == 4


def test_auto_complete_waits_for_a_unit_to_be_fully_pencilled(game: Game) -> None:
    """A lone mark in a half-pencilled row, column, or box is not filled."""
    digit: int = game.puzzle.solution[1]
    game.notes[1] = {digit, 9}
    game.notes[10] = {9}
    before: Snapshot = game.snapshot()
    assert game.pencil_mark_placements() == {}
    assert game.auto_complete_singles() == 0
    assert game.snapshot() == before

    game.notes[1] = {digit}
    assert game.pencil_mark_placements() == {}


def test_auto_complete_skips_wrong_lone_pencil_mark(game: Game) -> None:
    """Never enter a lone mark that disagrees with the solution, even with one legal digit."""
    singles_game: Game = game_with_blanks(game, {1})
    singles_game.mark(1, 9)
    singles_game.undo_stack.clear()
    before: Snapshot = singles_game.snapshot()
    assert singles_game.auto_complete_singles() == 0
    assert singles_game.snapshot() == before


def test_auto_complete_waits_for_a_fully_pencilled_cell() -> None:
    """Leave r8c1 alone while a legal 4 is unmarked; fill 7 once a hint rules 4 out."""
    givens: tuple[int, ...] = tuple(
        map(
            int, "043000610106000502500000009001020700050000020090705060600402003000080000030609070"
        )
    )
    solution: tuple[int, ...] = tuple(
        map(
            int, "943258617186947532572361489361824795857196324294735861618472953729583146435619278"
        )
    )
    values: list[int] = list(
        map(
            int, "943258617186007502572000009061024705050000020290735061610472053020583106035619270"
        )
    )
    game: Game = Game(
        Puzzle("manual-single-regression", givens, solution, 5.6, "Expert"),
        values=values,
        notes=candidates(values),
    )
    game.notes[63] = {7}
    assert game.logical_candidates()[63] == {4, 7}
    assert 63 not in game.pencil_mark_placements()
    game.notes[63] = {4, 7}
    assert 63 not in game.pencil_mark_placements()
    assert game.eliminate(((63, 4),))
    assert game.notes[63] == game.logical_candidates()[63] == {7}
    assert game.pencil_mark_placements().get(63) == 7
    before: Snapshot = game.snapshot()

    assert game.auto_complete_singles() > 0
    assert game.values[63] == 7
    assert not game.wrong_answers()
    assert game.undo()
    assert game.snapshot() == before


@pytest.mark.parametrize("cleanup", [True, False])
def test_auto_complete_cascades_with_or_without_cleanup(game: Game, cleanup: bool) -> None:
    """Each placement can leave new lone marks; stale marks never block a legal fill."""
    board: Game = marked_game_with_blanks(game, SINGLES_BLANKS)
    before: Snapshot = board.snapshot()
    assert board.auto_complete_singles(cleanup) == len(SINGLES_BLANKS)
    assert board.complete
    assert board.undo_stack == [before]


def test_auto_complete_stops_without_forced_singles(game: Game) -> None:
    """Leave the board and history unchanged when no forced placement exists."""
    before: Snapshot = game.snapshot()
    assert game.auto_complete_singles() == 0
    assert game.snapshot() == before
    assert not game.undo_stack


def test_auto_complete_refuses_incorrect_answers(game: Game) -> None:
    """Do not derive placements from a board containing an incorrect answer."""
    game.set_value(1, 3)
    game.mark(2, game.puzzle.solution[2])
    before: Snapshot = game.snapshot()
    assert game.auto_complete_singles() == 0
    assert game.snapshot() == before


def test_pause_blocks_edits(game: Game) -> None:
    """Pausing prevents direct changes and undo/redo."""
    game.mark(1, 8)
    game.mark(2, game.puzzle.solution[2])
    game.paused = True
    before: Snapshot = game.snapshot()
    assert not game.set_value(1, 2)
    assert not game.mark(1, 4)
    assert not game.clear(1)
    assert not game.fill_candidates()
    assert game.auto_complete_singles() == 0
    assert not game.undo()
    assert game.snapshot() == before


def test_complete_requires_correct_solution(game: Game) -> None:
    """A filled board is complete only if its values solve the puzzle."""
    game.values = list(game.puzzle.solution)
    assert game.complete
    game.values[1] = 1
    assert not game.complete


def test_solver_detects_no_solution_and_multiple_solutions(game: Game) -> None:
    """The catalog validator distinguishes invalid, unique, and ambiguous boards."""
    values: list[int] = list(game.puzzle.solution)
    values[1] = 0
    assert solve(values) == [game.puzzle.solution]
    values[1] = 1
    assert conflicts(values)
    assert solve(values) == []
    assert len(solve([0] * 81)) == 2
    assert solve([0] * 80) == []


def test_preferences_validate_values() -> None:
    """Ignore malformed settings while preserving recognized choices."""
    prefs: Preferences = Preferences.from_dict(
        {
            "appearance": "Dark",
            "theme": "Warm Paper",
            "error_check": "bad",
            "highlight_digits": "false",
        }
    )
    assert prefs.appearance == "Dark"
    assert prefs.theme == "Warm Paper"
    assert prefs.error_check == "Rule Conflicts"
    assert prefs.highlight_digits is True
    assert Preferences.from_dict({}).theme == "Default"
    assert Preferences.from_dict({}).auto_complete_speed == "Instant"
    for speed in ("Instant", "Fast", "Medium", "Slow"):
        saved: dict[str, object] = {"auto_complete_speed": speed, "preferences_version": 2}
        assert Preferences.from_dict(saved).auto_complete_speed == speed
    assert Preferences.from_dict({"auto_complete_speed": "slow"}).auto_complete_speed == "Instant"
    assert Preferences.from_dict({"theme": "Unknown"}).theme == "Default"


def test_old_fast_auto_complete_setting_loads_as_instant() -> None:
    """Fast meant fill-at-once before Instant existed, so older saved settings keep that."""
    for speed in ("Fast", "Medium", "Slow"):
        expected: str = "Instant" if speed == "Fast" else speed
        assert Preferences.from_dict({"auto_complete_speed": speed}).auto_complete_speed == expected
    assert Preferences.from_dict({"auto_complete_speed": "Fast"}).preferences_version == 2


def test_candidate_stroke_repeats_as_removal(game: Game) -> None:
    """Choose one stroke action from its first cell so repeating a drag erases it."""
    cells: tuple[int, ...] = (1, 2)
    game.begin_gesture()
    operation: str = game.candidate_stroke_operation(cells[0], 4)
    for index in cells:
        game.mark(index, 4, operation)
    assert game.end_gesture()
    assert all(4 in game.notes[index] for index in cells)

    game.begin_gesture()
    operation = game.candidate_stroke_operation(cells[0], 4)
    for index in cells:
        game.mark(index, 4, operation)
    assert game.end_gesture()
    assert all(4 not in game.notes[index] for index in cells)
    assert game.undo()
    assert all(4 in game.notes[index] for index in cells)


def test_candidate_stroke_can_force_removal(game: Game) -> None:
    """Let Option request an idempotent removal stroke from an unmarked cell."""
    assert game.candidate_stroke_operation(1, 7, force_remove=True) == "remove"


def test_completed_digits_follow_answers_and_undo(game: Game) -> None:
    """Count givens and answers, ignore notes, and update completion after erase or undo."""
    positions: list[int] = [i for i, digit in enumerate(game.puzzle.solution) if digit == 1]
    for index in positions[1:-1]:
        game.set_value(index, 1)
    game.mark(positions[-1], 1)
    assert 1 not in game.completed_digits
    game.set_value(positions[-1], 1)
    assert 1 in game.completed_digits
    game.undo()
    assert 1 not in game.completed_digits
    game.redo()
    assert 1 in game.completed_digits
    game.clear(positions[-1])
    assert 1 not in game.completed_digits


def test_completed_digits_do_not_reveal_solution_correctness(game: Game) -> None:
    """Dimming is a visible-entry count even when duplicate answers are incorrect."""
    for index in range(1, 10):
        game.set_value(index, 2)
    assert game.wrong_answers()
    assert 2 in game.completed_digits


def test_completed_digit_preference_supports_old_saves_and_opt_out() -> None:
    """Enable dimming for older settings while honoring a saved opt-out."""
    assert Preferences.from_dict({}).dim_completed_digits
    assert not Preferences.from_dict({"dim_completed_digits": False}).dim_completed_digits


def test_answer_drag_preference_supports_old_saves_and_opt_out() -> None:
    """Enable candidate painting for older settings while honoring a saved opt-out."""
    assert Preferences.from_dict({}).drag_answers_as_candidates
    assert not Preferences.from_dict(
        {"drag_answers_as_candidates": False}
    ).drag_answers_as_candidates
