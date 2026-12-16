# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Step through Auto Complete one cell at a time so each placement can be watched."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from sudoku.model import Game


@dataclass(frozen=True)
class Pace:
    """Seconds spent on each visible step of an animated Auto Complete run."""

    digit: float
    move_step: float
    reason: float
    placed: float


PACES: dict[str, Pace] = {
    "Medium": Pace(digit=0.5, move_step=0.09, reason=1.0, placed=0.7),
    "Slow": Pace(digit=1.5, move_step=0.09, reason=1.75, placed=1.25),
}


class Cancellable(Protocol):
    """A pending timer callback that can be withdrawn."""

    def cancel(self) -> None:
        """Stop the callback from running."""


Scheduler = Callable[[float, Callable[[], None]], Cancellable]


class SlowAutoComplete:
    """Animate Auto Complete: pick the digit, walk the selection, show the reason, fill.

    The run uses the same passes as fast Auto Complete. Every callback first checks that
    the board still matches what the run left behind, so an undo, a typed answer, a pause,
    or a new game ends the run quietly instead of fighting the player.
    """

    def __init__(
        self,
        game: Game,
        cleanup: bool,
        *,
        pace: Pace,
        schedule: Scheduler,
        current_game: Callable[[], Game],
        show: Callable[[frozenset[int]], None],
        placed: Callable[[], None],
        finished: Callable[[], None],
    ) -> None:
        """Prepare a run; the callbacks redraw the board and report placements and the end."""
        self.game: Game = game
        self.cleanup: bool = cleanup
        self.pace: Pace = pace
        self.schedule: Scheduler = schedule
        self.current_game: Callable[[], Game] = current_game
        self.show: Callable[[frozenset[int]], None] = show
        self.placed_callback: Callable[[], None] = placed
        self.finished: Callable[[], None] = finished
        self.queue: list[tuple[int, int]] = []
        self.target: tuple[int, int] | None = None
        self.reason: frozenset[int] = frozenset()
        self.pending: Cancellable | None = None
        self.expected: tuple[int, ...] = ()
        self.active: bool = False
        self.completed: int = 0

    def start(self) -> bool:
        """Begin the animation, or report that no cell can be filled."""
        self.queue = self.game.auto_complete_round()
        if not self.queue:
            return False
        self.active = True
        self.expected = tuple(self.game.values)
        self.later(0.0, self.advance)
        return True

    def later(self, delay: float, step: Callable[[], None]) -> None:
        """Run one step after a delay, unless the board changed in the meantime."""

        def guarded() -> None:
            self.pending = None
            if not self.active:
                return
            if not self.still_valid():
                self.stop()
                return
            step()

        self.pending = self.schedule(delay, guarded)

    def still_valid(self) -> bool:
        """Confirm the run still owns the board it started on."""
        game: Game = self.game
        return (
            self.current_game() is game
            and game.can_edit_board
            and tuple(game.values) == self.expected
        )

    def advance(self) -> None:
        """Make the next digit active, starting a fresh pass when the current one is used up.

        The digit becomes active before the selection moves, so its matching pencil marks
        are highlighted while the selection travels to the cell.
        """
        while self.queue and self.game.values[self.queue[0][0]]:
            self.queue.pop(0)
        if not self.queue:
            self.queue = self.game.auto_complete_round()
        if not self.queue:
            self.stop()
            return
        self.target = self.queue.pop(0)
        self.game.active_digit = self.target[1]
        self.show(frozenset())
        self.later(self.pace.digit, self.move)

    def move(self) -> None:
        """Walk the selection one cell at a time toward the target."""
        assert self.target is not None
        index: int = self.target[0]
        selected: int = self.game.selected
        if selected == index:
            self.reason = self.game.auto_complete_reason(*self.target)
            self.show(self.reason)
            self.later(self.pace.reason, self.place)
            return
        row, column = divmod(selected, 9)
        target_row, target_column = divmod(index, 9)
        row += (target_row > row) - (target_row < row)
        column += (target_column > column) - (target_column < column)
        self.game.selected = row * 9 + column
        self.show(frozenset())
        self.later(self.pace.move_step, self.move)

    def place(self) -> None:
        """Fill the target cell, then hold the result on screen briefly."""
        assert self.target is not None
        index, digit = self.target
        end_round: bool = not any(not self.game.values[cell] for cell, _ in self.queue)
        if self.game.place_auto_complete(index, digit, self.cleanup, end_round=end_round):
            self.completed += 1
        self.expected = tuple(self.game.values)
        if self.game.complete:
            self.stop()
            self.placed_callback()
            return
        self.placed_callback()
        self.show(self.reason)
        self.later(self.pace.placed, self.advance)

    def stop(self) -> None:
        """End the run, withdraw any pending step, and clear the highlight."""
        if self.pending is not None:
            self.pending.cancel()
            self.pending = None
        was_active: bool = self.active
        self.active = False
        self.target = None
        self.reason = frozenset()
        self.queue = []
        if was_active:
            self.show(frozenset())
            self.finished()

    def finish_fast(self) -> int:
        """Stop animating and fill everything that remains as one edit."""
        self.stop()
        return self.game.auto_complete_singles(self.cleanup)
