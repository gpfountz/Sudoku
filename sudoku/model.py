# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Game state, preferences, reversible edits, and candidate painting."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from sudoku.corner_slots import STARTING_SLOTS, Slots, align_slots
from sudoku.engine import BOXES, COLUMNS, DIGITS, PEERS, ROWS, UNITS, candidates, conflicts
from sudoku.theme_names import THEME_NAMES

LEVELS: tuple[str, ...] = ("Easy", "Medium", "Hard", "Expert", "Master", "Extreme")
COMPLETION_RANKS: tuple[str, ...] = ("Good", "Great", "Excellent")
MARK_STYLES: tuple[str, ...] = ("Fixed Grid", "Corner", "Center", "Combined")
MARK_TYPES: tuple[str, ...] = ("Center", "Corner")
AUTO_COMPLETE_SPEEDS: tuple[str, ...] = ("Instant", "Fast", "Medium", "Slow")
PREFERENCES_VERSION: int = 2


@dataclass(frozen=True)
class Puzzle:
    """A validated, uniquely solvable puzzle with an optional published rating."""

    identifier: str
    givens: tuple[int, ...]
    solution: tuple[int, ...]
    rating: float | None
    level: str


@dataclass
class Preferences:
    """Persistent presentation and input choices with explicit defaults."""

    appearance: str = "System"
    theme: str = "Default"
    window_full_screen: bool = False
    input_order: str = "Cell First"
    error_check: str = "Rule Conflicts"
    auto_complete_speed: str = "Instant"
    mark_style: str = "Fixed Grid"
    combined_fill: str = "Center"
    highlight_digits: bool = True
    dim_completed_digits: bool = True
    highlight_peers: bool = True
    drag_answers_as_candidates: bool = True
    cleanup_notes: bool = True
    show_timer: bool = True
    game_sounds: bool = False
    avoid_long_chains: bool = False
    daily_enabled: bool = False
    daily_minimum: str = "Easy"
    daily_maximum: str = "Extreme"
    preferences_version: int = PREFERENCES_VERSION

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Preferences":
        """Load recognized, correctly typed settings while tolerating new fields."""
        result: Preferences = cls()
        choices: dict[str, tuple[str, ...]] = {
            "appearance": ("System", "Light", "Dark"),
            "theme": THEME_NAMES,
            "input_order": ("Cell First", "Number First"),
            "error_check": ("Off", "Rule Conflicts", "Against Solution"),
            "auto_complete_speed": AUTO_COMPLETE_SPEEDS,
            "mark_style": MARK_STYLES,
            "combined_fill": MARK_TYPES,
            "daily_minimum": LEVELS,
            "daily_maximum": LEVELS,
        }
        for name, options in choices.items():
            if data.get(name) in options:
                setattr(result, name, data[name])
        if _saved_version(data) < 2 and result.auto_complete_speed == "Fast":
            result.auto_complete_speed = "Instant"
        if LEVELS.index(result.daily_minimum) > LEVELS.index(result.daily_maximum):
            result.daily_minimum = "Easy"
            result.daily_maximum = "Extreme"
        for name in (
            "window_full_screen",
            "highlight_digits",
            "dim_completed_digits",
            "highlight_peers",
            "drag_answers_as_candidates",
            "cleanup_notes",
            "show_timer",
            "game_sounds",
            "avoid_long_chains",
            "daily_enabled",
        ):
            if type(data.get(name)) is bool:
                setattr(result, name, data[name])
        return result


def _saved_version(data: dict[str, Any]) -> int:
    """Read the saved preferences format, treating files from before versioning as version 1.

    Version 1 files used Fast for what is now Instant, so loading them keeps that behavior.
    """
    version: Any = data.get("preferences_version")
    return version if type(version) is int else 1


@dataclass(frozen=True)
class Snapshot:
    """One reversible board state, including verified hint eliminations.

    ``notes`` lists what a cell can be and is drawn in the Fixed Grid and Center styles.
    ``corners`` holds the separate corner marks. ``corner_slots`` is where each digit's corner
    marks were drawn, so undo puts them back; it is not itself a change to the board.
    """

    values: tuple[int, ...]
    notes: tuple[frozenset[int], ...]
    excluded: tuple[frozenset[int], ...]
    colors: tuple[int, ...]
    corners: tuple[frozenset[int], ...] = (frozenset(),) * 81
    corner_slots: Slots = field(default=STARTING_SLOTS, compare=False)


@dataclass
class Game:
    """Own all board mutations without depending on the GUI toolkit."""

    puzzle: Puzzle
    values: list[int] = field(default_factory=list)
    notes: list[set[int]] = field(default_factory=lambda: [set() for _ in range(81)])
    excluded: list[set[int]] = field(default_factory=lambda: [set() for _ in range(81)])
    colors: list[int] = field(default_factory=lambda: [0] * 81)
    corners: list[set[int]] = field(default_factory=lambda: [set() for _ in range(81)])
    corner_slots: Slots = STARTING_SLOTS
    # The controller copies these from the preferences; they are not part of a saved game.
    mark_style: str = "Fixed Grid"
    combined_fill: str = "Center"
    # Whether Corner or Center was picked last in Combined, or None before the first pick.
    corner_entry: bool | None = None
    undo_stack: list[Snapshot] = field(default_factory=list)
    redo_stack: list[Snapshot] = field(default_factory=list)
    elapsed: float = 0.0
    selected: int = 40
    active_digit: int = 1
    note_mode: bool = False
    color_mode: bool = False
    active_color: int = 1
    paused: bool = False
    attempt_id: str = field(default_factory=lambda: uuid4().hex)
    viewed_hint_stages: set[str] = field(default_factory=set)
    viewed_hints: set[str] | None = field(default_factory=set)
    revealed_cells: set[int] = field(default_factory=set)
    incorrect_entries: set[tuple[int, int]] = field(default_factory=set)
    solved_at: str | None = None
    completion_rank: str | None = None
    _group: Snapshot | None = None

    def __post_init__(self) -> None:
        """Start a new board from its immutable givens when no values were supplied."""
        if not self.values:
            self.values = list(self.puzzle.givens)

    def snapshot(self) -> Snapshot:
        """Capture immutable board content for history and persistence."""
        return Snapshot(
            tuple(self.values),
            tuple(map(frozenset, self.notes)),
            tuple(map(frozenset, self.excluded)),
            tuple(self.colors),
            tuple(map(frozenset, self.corners)),
            self.corner_slots,
        )

    def restore(self, state: Snapshot) -> None:
        """Restore board content without changing the active tool or timer."""
        self.values = list(state.values)
        self.notes = list(map(set, state.notes))
        self.excluded = list(map(set, state.excluded))
        self.colors = list(state.colors)
        self.corners = list(map(set, state.corners))
        self.corner_slots = state.corner_slots
        self.align_corners()

    def align_corners(self) -> None:
        """Move digits' corner marks only as needed to line up and read in order everywhere."""
        self.corner_slots = align_slots(self.corners, self.corner_slots)

    def _record(self, before: Snapshot) -> bool:
        """Record changed content unless a larger painting transaction owns it."""
        changed: bool = before != self.snapshot()
        if changed:
            self.align_corners()
        if changed and self._group is None:
            self.undo_stack.append(before)
            self.undo_stack = self.undo_stack[-200:]
            self.redo_stack.clear()
        return changed

    def begin_gesture(self) -> None:
        """Group a sequence of pointer or keyboard edits into one undo action."""
        if self._group is None and self.can_edit_board:
            self._group = self.snapshot()

    def end_gesture(self) -> bool:
        """Commit the pending gesture, if it changed the board."""
        if self._group is None:
            return False
        before: Snapshot = self._group
        self._group = None
        return self._record(before)

    @property
    def shows_corners(self) -> bool:
        """Report whether the mark style displays corner marks."""
        return self.mark_style in ("Corner", "Combined")

    @property
    def shows_notes(self) -> bool:
        """Report whether the mark style displays the marks for what a cell can be."""
        return self.mark_style != "Corner"

    @property
    def enters_corners(self) -> bool:
        """Report whether mark entry edits corner marks.

        Combined follows the Fill in Combined setting until Corner or Center is picked.
        """
        if self.mark_style != "Combined":
            return self.mark_style == "Corner"
        if self.corner_entry is None:
            return self.combined_fill == "Corner"
        return self.corner_entry

    def dims_marks(self, corner: bool) -> bool:
        """Report whether Combined dims a mark type because entry would edit the other one.

        Every entry mode dims, since dragging in Answers mode also paints the chosen type.
        """
        return self.mark_style == "Combined" and corner != self.enters_corners

    def entry_marks(self, corner: bool | None = None) -> list[set[int]]:
        """Return the marks that entry edits, or the explicitly chosen type."""
        return self.corners if (self.enters_corners if corner is None else corner) else self.notes

    def cell_marks(self, index: int) -> set[int]:
        """Combine every mark the current style displays in one cell."""
        return (self.notes[index] if self.shows_notes else set()) | (
            self.corners[index] if self.shows_corners else set()
        )

    def _place(self, index: int, digit: int, cleanup: bool) -> None:
        """Fill a cell, dropping its marks and optionally the digit's peer marks."""
        self.values[index] = digit
        for marks in (self.notes, self.corners):
            marks[index].clear()
            if digit and cleanup:
                for peer in PEERS[index]:
                    marks[peer].discard(digit)

    def can_edit_answer(self, index: int, error_check: str = "Off") -> bool:
        """Protect givens and answers verified by the active solution-checking policy."""
        return (
            self.can_edit_board
            and not self.puzzle.givens[index]
            and not (
                error_check == "Against Solution"
                and self.values[index] == self.puzzle.solution[index]
            )
        )

    def set_value(
        self, index: int, digit: int, cleanup: bool = True, *, error_check: str = "Off"
    ) -> bool:
        """Enter or clear an answer, optionally cleaning peer notes atomically."""
        if not self.can_edit_answer(index, error_check) or digit not in range(10):
            return False
        before: Snapshot = self.snapshot()
        if self.values[index] == digit:
            return False
        self._place(index, digit, cleanup)
        if digit and digit != self.puzzle.solution[index]:
            self.incorrect_entries.add((index, digit))
        self.excluded = [set() for _ in range(81)]
        return self._record(before)

    def mark(
        self, index: int, digit: int, operation: str = "toggle", *, corner: bool | None = None
    ) -> bool:
        """Toggle, add, or remove a candidate without editing filled cells.

        ``corner`` chooses corner or center marks; by default the current entry type is used.
        """
        if not self.can_edit_board or self.values[index] or digit not in DIGITS:
            return False
        before: Snapshot = self.snapshot()
        marks: set[int] = self.entry_marks(corner)[index]
        if operation == "remove" or (operation == "toggle" and digit in marks):
            marks.discard(digit)
        else:
            marks.add(digit)
        return self._record(before)

    def candidate_stroke_operation(self, index: int, digit: int, force_remove: bool = False) -> str:
        """Choose one add/remove action for a candidate stroke from its first cell."""
        if force_remove or digit in self.entry_marks()[index]:
            return "remove"
        return "add"

    def color_stroke_operation(self, index: int) -> str:
        """Choose one color or eraser action for an entire stroke."""
        if self.active_color == 9:
            return "remove"
        return "remove" if self.colors[index] == self.active_color else "add"

    def paint_color(self, index: int, operation: str = "toggle") -> bool:
        """Set or clear a cell highlight, including on givens and filled cells."""
        if not self.can_edit_board or not 0 <= index < 81:
            return False
        before: Snapshot = self.snapshot()
        if operation == "remove" or self.active_color == 9:
            self.colors[index] = 0
        elif operation == "toggle" and self.colors[index] == self.active_color:
            self.colors[index] = 0
        else:
            self.colors[index] = self.active_color
        return self._record(before)

    def clear_all_colors(self) -> bool:
        """Remove every cell highlight as one reversible board edit."""
        if not self.can_edit_board:
            return False
        before: Snapshot = self.snapshot()
        self.colors = [0] * 81
        return self._record(before)

    def clear(self, index: int, *, error_check: str = "Off") -> bool:
        """Clear both an editable answer and its displayed marks in one action."""
        if not self.can_edit_answer(index, error_check):
            return False
        before: Snapshot = self.snapshot()
        self.values[index] = 0
        if self.shows_notes:
            self.notes[index].clear()
        if self.shows_corners:
            self.corners[index].clear()
        self.excluded = [set() for _ in range(81)]
        return self._record(before)

    def fill_candidates(self, combined_fill: str = "Center") -> bool:
        """Replace one type of mark with legal candidates based only on current constraints.

        ``combined_fill`` chooses corner or center marks in the Combined style. The other
        styles fill the marks they display.
        """
        if not self.can_edit_board:
            return False
        before: Snapshot = self.snapshot()
        if self.mark_style == "Corner" or (
            self.mark_style == "Combined" and combined_fill == "Corner"
        ):
            self.corners = candidates(self.values)
        else:
            self.notes = candidates(self.values)
        return self._record(before)

    def forced_single_placements(self) -> dict[int, int]:
        """Find naked and hidden singles without consulting manual notes or the solution."""
        options: list[set[int]] = self.logical_candidates()
        placements: dict[int, int] = {
            index: next(iter(available))
            for index, available in enumerate(options)
            if len(available) == 1
        }
        for unit in UNITS:
            for digit in sorted(DIGITS):
                cells: list[int] = [index for index in unit if digit in options[index]]
                if len(cells) == 1:
                    index: int = cells[0]
                    existing: int | None = placements.get(index)
                    if existing is not None and existing != digit:
                        return {}
                    placements[index] = digit
        return placements

    def pencil_marks(self) -> list[set[int]]:
        """Return the displayed pencil marks for empty cells, joining corner and center marks."""
        return [
            set() if value else self.cell_marks(index) for index, value in enumerate(self.values)
        ]

    def pencil_mark_placements(self) -> dict[int, int]:
        """Find pencil marks that stand alone in a fully pencilled cell or unit.

        A cell qualifies when its only mark is the digit and every digit the placed numbers
        still allow there is marked. A row, column, or box qualifies when exactly one cell
        has the digit marked and every empty cell that could legally hold it is marked, so
        a half-pencilled unit never counts. The mark must also match the solution; a board
        without pencil marks has no placements.
        """
        marks: list[set[int]] = self.pencil_marks()
        legal: list[set[int]] = self.logical_candidates()
        proposals: set[tuple[int, int]] = {
            (index, next(iter(cell)))
            for index, cell in enumerate(marks)
            if len(cell) == 1 and legal[index] <= cell
        }
        for unit in UNITS:
            for digit in DIGITS:
                cells: list[int] = [index for index in unit if digit in marks[index]]
                if len(cells) == 1 and self._unit_fully_marked(unit, digit, marks, legal):
                    proposals.add((cells[0], digit))
        return {index: digit for index, digit in proposals if digit == self.puzzle.solution[index]}

    def _unit_fully_marked(
        self,
        unit: tuple[int, ...],
        digit: int,
        marks: list[set[int]],
        legal: list[set[int]],
    ) -> bool:
        """Report whether every empty cell that could hold the digit has it marked."""
        return all(digit in marks[cell] for cell in unit if digit in legal[cell])

    def _auto_complete_placements(self) -> dict[int, int]:
        """Auto Complete fills only pencil marks that stand alone in a cell or unit."""
        return self.pencil_mark_placements()

    def next_auto_complete(
        self, digit: int | None = None, near: int | None = None
    ) -> tuple[int, int] | None:
        """Choose the next Auto Complete placement, keeping to one digit while it lasts.

        A placement for the previous digit wins over any other, so the digits are completed
        one at a time. Among equal choices the cell closest to ``near`` comes first, then
        the lowest cell index.
        """
        if not self.can_edit_board or self.wrong_answers():
            return None
        placements: list[tuple[int, int]] = sorted(self._auto_complete_placements().items())
        if not placements:
            return None
        same: list[tuple[int, int]] = [item for item in placements if item[1] == digit]

        def distance(item: tuple[int, int]) -> int:
            """Return the king-move distance from ``near`` to the item's cell."""
            if near is None:
                return 0
            return max(abs(item[0] // 9 - near // 9), abs(item[0] % 9 - near % 9))

        return min(same or placements, key=lambda item: (distance(item), item[0]))

    def auto_complete_reason(self, index: int, digit: int) -> frozenset[int]:
        """Return the cell plus each fully pencilled unit where the mark stands alone."""
        marks: list[set[int]] = self.pencil_marks()
        legal: list[set[int]] = self.logical_candidates()
        units: tuple[tuple[int, ...], ...] = (
            BOXES[index // 27 * 3 + index % 9 // 3],
            ROWS[index // 9],
            COLUMNS[index % 9],
        )
        alone: list[tuple[int, ...]] = [
            unit
            for unit in units
            if digit in marks[index]
            and all(digit not in marks[cell] for cell in unit if cell != index)
            and self._unit_fully_marked(unit, digit, marks, legal)
        ]
        return frozenset(cell for unit in alone for cell in unit) | {index}

    def place_auto_complete(self, index: int, digit: int, cleanup: bool = True) -> bool:
        """Fill one Auto Complete cell as its own undoable edit.

        Hint exclusions stay in force: they were verified against the solution, so they
        remain sound after the placement and keep fully pencilled cells qualifying.
        """
        if not self.can_edit_board or self.values[index] or digit not in DIGITS:
            return False
        before: Snapshot = self.snapshot()
        self._place(index, digit, cleanup)
        return self._record(before)

    def auto_complete_singles(self, cleanup: bool = True) -> int:
        """Cascade lone pencil marks that match the solution in one board edit.

        Placements follow ``next_auto_complete``, finishing each digit before the next.
        """
        if not self.can_edit_board or self.wrong_answers():
            return 0
        before: Snapshot = self.snapshot()
        completed: int = 0
        digit: int | None = None
        index: int | None = None
        while (placement := self.next_auto_complete(digit, index)) is not None:
            index, digit = placement
            self._place(index, digit, cleanup)
            completed += 1
        self._record(before)
        return completed

    def clear_marks(
        self, cells: Iterable[int], digits: Iterable[int], corner_cells: Iterable[int] = ()
    ) -> bool:
        """Remove digits from every mark in the given cells as one edit.

        Cells in ``corner_cells`` lose only their corner marks for those digits.
        """
        if not self.can_edit_board:
            return False
        before: Snapshot = self.snapshot()
        cleared: set[int] = set(digits)
        for cell in cells:
            self.notes[cell] -= cleared
            self.corners[cell] -= cleared
        for cell in corner_cells:
            self.corners[cell] -= cleared
        return self._record(before)

    def eliminate(self, removals: tuple[tuple[int, int], ...]) -> bool:
        """Apply verified hint exclusions and show remaining candidates in affected cells."""
        if not self.can_edit_board:
            return False
        if any(
            self.values[index] or digit == self.puzzle.solution[index] for index, digit in removals
        ):
            raise ValueError("A hint attempted an invalid elimination")
        before: Snapshot = self.snapshot()
        legal: list[set[int]] = self.logical_candidates()
        for index, digit in removals:
            if not self.cell_marks(index):
                shown: list[set[int]] = self.notes if self.shows_notes else self.corners
                shown[index] = legal[index].copy()
            self.notes[index].discard(digit)
            self.corners[index].discard(digit)
            self.excluded[index].add(digit)
        return self._record(before)

    def logical_candidates(self) -> list[set[int]]:
        """Return sound candidates without trusting the player's manual pencil marks."""
        return [
            legal - excluded
            for legal, excluded in zip(candidates(self.values), self.excluded, strict=True)
        ]

    def undo(self) -> bool:
        """Reverse the most recent complete board edit."""
        self.end_gesture()
        if not self.can_edit_board or not self.undo_stack:
            return False
        self.redo_stack.append(self.snapshot())
        self.restore(self.undo_stack.pop())
        return True

    def redo(self) -> bool:
        """Reapply the most recently undone board edit."""
        if not self.can_edit_board or not self.redo_stack:
            return False
        self.undo_stack.append(self.snapshot())
        self.restore(self.redo_stack.pop())
        return True

    def errors(self, mode: str) -> set[int]:
        """Return answer errors for the chosen optional checking policy."""
        if mode == "Rule Conflicts":
            return conflicts(self.values)
        if mode == "Against Solution":
            return self.wrong_answers()
        return set()

    def wrong_answers(self) -> set[int]:
        """Identify incorrect filled answers without treating missing notes as errors."""
        return {
            i for i, value in enumerate(self.values) if value and value != self.puzzle.solution[i]
        }

    def rank_for_completion(self) -> str | None:
        """Award a rank when the attempt has complete assistance tracking."""
        if self.viewed_hints is None:
            return None
        if self.revealed_cells:
            return "Good"
        if not self.incorrect_entries and not self.viewed_hints:
            return "Excellent"
        if len(self.incorrect_entries) <= 2 and len(self.viewed_hints) <= 1:
            return "Great"
        return "Good"

    @property
    def completed_digits(self) -> frozenset[int]:
        """Count completed digits from filled cells without checking the solution."""
        return frozenset(digit for digit in DIGITS if self.values.count(digit) >= 9)

    @property
    def complete(self) -> bool:
        """Report completion only when every value matches the validated solution."""
        return tuple(self.values) == self.puzzle.solution

    @property
    def can_edit_board(self) -> bool:
        """Allow board edits only during unfinished, unpaused play."""
        return not self.paused and not self.complete

    def move(self, row_delta: int, column_delta: int) -> int:
        """Move within board bounds without wrapping rows or columns."""
        row: int = max(0, min(8, self.selected // 9 + row_delta))
        column: int = max(0, min(8, self.selected % 9 + column_delta))
        self.selected = row * 9 + column
        return self.selected
