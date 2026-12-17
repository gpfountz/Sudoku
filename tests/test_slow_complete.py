# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Drive slow Auto Complete with a manual clock instead of the AppKit run loop."""

from collections.abc import Callable

from sudoku.engine import candidates
from sudoku.model import Game, Puzzle
from sudoku.slow_complete import PACES, Pace, SlowAutoComplete, faster_speed

PACE: Pace = Pace(digit=0.4, move_step=0.1, reason=0.3, placed=0.2)

BLANKS: set[int] = {6, 10, 16, 20, 22, 37, 44, 54, 58, 63, 64, 66, 68, 72, 78}


class Pending:
    """One scheduled step that the test clock can run or the runner can cancel."""

    def __init__(self, delay: float, step: Callable[[], None]) -> None:
        """Hold the step and its delay."""
        self.delay: float = delay
        self.step: Callable[[], None] = step
        self.cancelled: bool = False

    def cancel(self) -> None:
        """Mark the step as withdrawn."""
        self.cancelled = True


class Harness:
    """Record what the runner shows and run its scheduled steps one at a time."""

    def __init__(self, game: Game, cleanup: bool = True) -> None:
        """Build a runner whose callbacks feed this harness."""
        self.game: Game = game
        self.queue: list[Pending] = []
        self.shown: list[frozenset[int]] = []
        self.selections: list[int] = []
        self.placements: int = 0
        self.placed_digits: list[tuple[int, int]] = []
        self.finished: int = 0
        self.run: SlowAutoComplete = SlowAutoComplete(
            game,
            cleanup,
            pace=PACE,
            schedule=self.schedule,
            current_game=lambda: self.game,
            show=self.show,
            placed=self.placed,
            finished=self.finish,
        )

    def schedule(self, delay: float, step: Callable[[], None]) -> Pending:
        """Queue a step instead of starting a real timer."""
        pending: Pending = Pending(delay, step)
        self.queue.append(pending)
        return pending

    def show(self, cells: frozenset[int]) -> None:
        """Record the highlight and where the selection was."""
        self.shown.append(cells)
        self.selections.append(self.game.selected)

    def placed(self) -> None:
        """Count a filled cell and note the active digit beside the value placed."""
        self.placements += 1
        self.placed_digits.append((self.game.active_digit, self.game.values[self.game.selected]))

    def finish(self) -> None:
        """Count the end of the run."""
        self.finished += 1

    def tick(self) -> float | None:
        """Run the next live step and return its delay."""
        while self.queue:
            pending: Pending = self.queue.pop(0)
            if not pending.cancelled:
                pending.step()
                return pending.delay
        return None

    def run_to_end(self, limit: int = 10_000) -> list[float]:
        """Run every step and return their delays."""
        delays: list[float] = []
        for _ in range(limit):
            delay: float | None = self.tick()
            if delay is None:
                return delays
            delays.append(delay)
        raise AssertionError("slow Auto Complete did not finish")


def blank_game(game: Game, blanks: set[int] = BLANKS) -> Game:
    """Make a solved board with the given cells empty and every candidate pencilled in."""
    givens: list[int] = list(game.puzzle.solution)
    for index in blanks:
        givens[index] = 0
    board: Game = Game(Puzzle("slow-test", tuple(givens), game.puzzle.solution, 1.0, "Easy"))
    board.notes = candidates(board.values)
    return board


def test_slow_run_walks_highlights_pauses_and_solves(game: Game) -> None:
    """Each cell is reached one step at a time, highlighted, held, filled, and held again."""
    board: Game = blank_game(game)
    board.selected = 0
    harness: Harness = Harness(board)
    assert harness.run.start()
    delays: list[float] = harness.run_to_end()
    assert board.complete
    assert harness.placements == len(BLANKS) == harness.run.completed
    assert harness.finished == 1
    assert not harness.run.active
    assert harness.shown[-1] == frozenset()
    assert delays.count(PACE.digit) == len(BLANKS)
    assert delays.count(PACE.reason) == len(BLANKS)
    assert delays.count(PACE.placed) == len(BLANKS) - 1
    assert PACE.move_step in delays
    for before, after in zip(harness.selections, harness.selections[1:], strict=False):
        assert abs(before // 9 - after // 9) <= 1 and abs(before % 9 - after % 9) <= 1
    assert len(board.undo_stack) == len(BLANKS)
    assert all(active == placed for active, placed in harness.placed_digits)


def test_reason_is_shown_before_the_cell_is_filled(game: Game) -> None:
    """The highlight appears on an empty target and stays while the answer is held."""
    board: Game = blank_game(game, {0})
    board.selected = 0
    board.active_digit = board.puzzle.solution[0] % 9 + 1
    harness: Harness = Harness(board)
    assert harness.run.start()
    harness.tick()
    assert board.active_digit == board.puzzle.solution[0]
    assert harness.shown[-1] == frozenset() and board.values[0] == 0
    harness.tick()
    assert harness.shown[-1] and board.values[0] == 0
    harness.tick()
    assert board.values[0] == board.puzzle.solution[0]
    assert board.complete and harness.finished == 1


def test_second_press_finishes_quickly_as_one_edit(game: Game) -> None:
    """Pressing Auto Complete mid-run cancels the animation and fills the rest at once."""
    board: Game = blank_game(game)
    harness: Harness = Harness(board)
    assert harness.run.start()
    while harness.placements < 3:
        harness.tick()
    assert harness.run.finish_fast() == len(BLANKS) - 3
    assert board.complete
    assert harness.finished == 1
    assert harness.tick() is None
    assert len(board.undo_stack) == 4


def test_player_edit_or_new_game_stops_the_run(game: Game) -> None:
    """A board change the run did not make ends it quietly without further placements."""
    board: Game = blank_game(game)
    harness: Harness = Harness(board)
    assert harness.run.start()
    while harness.placements < 1:
        harness.tick()
    board.undo()
    harness.run_to_end()
    assert harness.placements == 1 and harness.finished == 1 and not harness.run.active

    other: Game = blank_game(game)
    harness = Harness(other)
    assert harness.run.start()
    harness.game = blank_game(game)
    harness.run_to_end()
    assert harness.placements == 0 and harness.finished == 1


def test_pause_stops_the_run(game: Game) -> None:
    """Pausing hides the board, so the run ends rather than solving behind it."""
    board: Game = blank_game(game)
    harness: Harness = Harness(board)
    assert harness.run.start()
    board.paused = True
    harness.run_to_end()
    assert harness.placements == 0 and harness.finished == 1


def test_start_reports_when_nothing_can_be_filled(game: Game) -> None:
    """An empty pass leaves the caller to explain why nothing happened."""
    harness: Harness = Harness(game)
    assert not harness.run.start()
    assert harness.queue == [] and harness.finished == 0


def test_slow_pauses_longer_than_medium_at_every_step() -> None:
    """Settings offer Medium and Slow paces; Slow adds a quarter second to each pause."""
    medium: Pace = PACES["Medium"]
    slow: Pace = PACES["Slow"]
    assert (medium.digit, medium.reason, medium.placed) == (0.5, 1.0, 0.7)
    assert (slow.digit, slow.reason, slow.placed) == (1.5, 1.75, 1.25)
    assert medium.move_step == slow.move_step


def test_fast_is_about_twice_as_quick_as_medium() -> None:
    """Fast animates each step in roughly half Medium's time; Instant has no animation."""
    fast: Pace = PACES["Fast"]
    medium: Pace = PACES["Medium"]
    assert (fast.digit, fast.move_step, fast.reason, fast.placed) == (0.25, 0.05, 0.5, 0.35)
    for name in ("digit", "move_step", "reason", "placed"):
        assert getattr(fast, name) < getattr(medium, name)
    assert "Instant" not in PACES


def test_each_step_up_moves_one_speed_toward_instant() -> None:
    """Slow steps to Medium, Medium to Fast, Fast to Instant, and Instant stays put."""
    assert faster_speed("Slow") == "Medium"
    assert faster_speed("Medium") == "Fast"
    assert faster_speed("Fast") == "Instant"
    assert faster_speed("Instant") == "Instant"


def test_changing_pace_restarts_the_current_wait_at_the_new_length(game: Game) -> None:
    """A mid-run speed-up shortens the step already waiting, not only the ones after it."""
    board: Game = blank_game(game)
    board.selected = 0
    harness: Harness = Harness(board)
    assert harness.run.start()
    harness.tick()
    waiting: Pending = harness.queue[-1]
    assert waiting.delay == PACE.digit
    quicker: Pace = Pace(digit=0.01, move_step=0.01, reason=0.02, placed=0.03)
    harness.run.change_pace(quicker)
    assert waiting.cancelled
    assert harness.queue[-1].delay == quicker.digit
    delays: list[float] = harness.run_to_end()
    assert board.complete and harness.finished == 1
    assert PACE.reason not in delays and quicker.reason in delays
