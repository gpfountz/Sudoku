# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Step through Auto Complete one cell at a time so each placement can be watched."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from sudoku.model import AUTO_COMPLETE_SPEEDS, Game


@dataclass(frozen=True)
class Pace:
    """Seconds spent on each visible step of an animated Auto Complete run."""

    digit: float
    move_step: float
    reason: float
    placed: float


PACES: dict[str, Pace] = {
    "Fast": Pace(digit=0.25, move_step=0.05, reason=0.5, placed=0.35),
    "Medium": Pace(digit=0.5, move_step=0.09, reason=1.0, placed=0.7),
    "Slow": Pace(digit=1.5, move_step=0.09, reason=1.75, placed=1.25),
}


def faster_speed(speed: str) -> str:
    """Return the next quicker Auto Complete speed; Instant is already the quickest."""
    position: int = AUTO_COMPLETE_SPEEDS.index(speed) if speed in AUTO_COMPLETE_SPEEDS else 0
    return AUTO_COMPLETE_SPEEDS[max(position - 1, 0)]


Stage = Literal["digit", "move_step", "reason", "placed"]


class Cancellable(Protocol):
    """A pending timer callback that can be withdrawn."""

    def cancel(self) -> None:
        """Stop the callback from running."""


Scheduler = Callable[[float, Callable[[], None]], Cancellable]


class SlowAutoComplete:
    """Animate Auto Complete: pick the digit, walk the selection, show the reason, fill.

    The run picks cells the same way as fast Auto Complete. Every callback first checks that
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
        self.target: tuple[int, int] | None = None
        self.reason: frozenset[int] = frozenset()
        self.pending: Cancellable | None = None
        self.pending_step: Callable[[], None] | None = None
        self.pending_stage: Stage | None = None
        self.expected: tuple[int, ...] = ()
        self.active: bool = False
        self.completed: int = 0

    def start(self) -> bool:
        """Begin the animation, or report that no cell can be filled."""
        if self.game.next_auto_complete() is None:
            return False
        self.active = True
        self.expected = tuple(self.game.values)
        self.later(None, self.advance)
        return True

    def later(self, stage: Stage | None, step: Callable[[], None]) -> None:
        """Run one step after the pace's delay for ``stage`` (none: at once), if still valid."""

        def guarded() -> None:
            self.pending = None
            self.pending_step = None
            self.pending_stage = None
            if not self.active:
                return
            if not self.still_valid():
                self.stop()
                return
            step()

        delay: float = getattr(self.pace, stage) if stage is not None else 0.0
        self.pending_step = step
        self.pending_stage = stage
        self.pending = self.schedule(delay, guarded)

    def change_pace(self, pace: Pace) -> None:
        """Switch to another pace mid-run, restarting the current wait at the new length."""
        self.pace = pace
        step: Callable[[], None] | None = self.pending_step
        if not self.active or self.pending is None or step is None:
            return
        self.pending.cancel()
        self.later(self.pending_stage, step)

    def still_valid(self) -> bool:
        """Confirm the run still owns the board it started on."""
        game: Game = self.game
        return (
            self.current_game() is game
            and game.can_edit_board
            and tuple(game.values) == self.expected
        )

    def advance(self) -> None:
        """Make the next digit active, staying on the previous digit while it has placements.

        The digit becomes active before the selection moves, so its matching pencil marks
        are highlighted while the selection travels to the nearest qualifying cell.
        """
        previous: int | None = self.target[1] if self.target is not None else None
        self.target = self.game.next_auto_complete(previous, self.game.selected)
        if self.target is None:
            self.stop()
            return
        self.game.active_digit = self.target[1]
        self.show(frozenset())
        self.later("digit", self.move)

    def move(self) -> None:
        """Walk the selection one cell at a time toward the target."""
        assert self.target is not None
        index: int = self.target[0]
        selected: int = self.game.selected
        if selected == index:
            self.reason = self.game.auto_complete_reason(*self.target)
            self.show(self.reason)
            self.later("reason", self.place)
            return
        row, column = divmod(selected, 9)
        target_row, target_column = divmod(index, 9)
        row += (target_row > row) - (target_row < row)
        column += (target_column > column) - (target_column < column)
        self.game.selected = row * 9 + column
        self.show(frozenset())
        self.later("move_step", self.move)

    def place(self) -> None:
        """Fill the target cell, then hold the result on screen briefly."""
        assert self.target is not None
        index, digit = self.target
        if self.game.place_auto_complete(index, digit, self.cleanup):
            self.completed += 1
        self.expected = tuple(self.game.values)
        if self.game.complete:
            self.stop()
            self.placed_callback()
            return
        self.placed_callback()
        self.show(self.reason)
        self.later("placed", self.advance)

    def stop(self) -> None:
        """End the run, withdraw any pending step, and clear the highlight."""
        if self.pending is not None:
            self.pending.cancel()
            self.pending = None
        self.pending_step = None
        self.pending_stage = None
        was_active: bool = self.active
        self.active = False
        self.target = None
        self.reason = frozenset()
        if was_active:
            self.show(frozenset())
            self.finished()

    def finish_fast(self) -> int:
        """Stop animating and fill everything that remains as one edit."""
        self.stop()
        return self.game.auto_complete_singles(self.cleanup)
