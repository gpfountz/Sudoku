# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

"""Regression coverage for the Expert puzzles used to calibrate the chain limit."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from sudoku.catalog import Catalog
from sudoku.model import Puzzle
from sudoku.puzzle_filter import solves_without_long_chains


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [("1d0d329e9f551650", False), ("a51200baa647c437", False), ("67b996db6e9ecc49", True)],
)
def test_short_chain_screen_on_reviewed_expert_puzzles(identifier: str, expected: bool) -> None:
    """Reject the two long-chain attempts and still accept an Expert puzzle solved with wings."""
    catalog: Catalog = Catalog(Path(__file__).resolve().parents[1] / "sudoku/data/catalog")
    puzzle: Puzzle | None = catalog["Expert"].find(identifier)
    assert puzzle is not None
    assert solves_without_long_chains(puzzle) is expected


def test_hints_follow_the_short_chain_cap() -> None:
    """Offer the screen's Finned X-Wing, not a seven-cell XY-Chain, when chains are capped."""
    from sudoku.hints import Hint, hint_searches, iter_hints
    from sudoku.model import Game
    from sudoku.puzzle_filter import SHORT_CHAIN_MAX_LINKS

    catalog: Catalog = Catalog(Path(__file__).resolve().parents[1] / "sudoku/data/catalog")
    puzzle: Puzzle | None = catalog["Expert"].find("53dbdeb14a09722e")
    assert puzzle is not None
    assert solves_without_long_chains(puzzle)
    game: Game = Game(puzzle)
    searches = hint_searches(game, max_chain_links=SHORT_CHAIN_MAX_LINKS)
    # Apply the screen's first seven rounds, which use no chains past the cap.
    for _ in range(7):
        options: list[set[int]] = game.logical_candidates()
        deductions: list[Hint] = next(
            (found for search in searches if (found := list(search(options)))), []
        )
        for hint in deductions:
            for index, digit in hint.placements:
                game.values[index] = digit
            for index, digit in hint.eliminations:
                game.excluded[index].add(digit)
    game.notes = [set(digits) for digits in game.logical_candidates()]
    uncapped: Hint = next(iter_hints(game))
    assert uncapped.technique == "XY-Chain"
    assert len(uncapped.focus) == 7
    capped: Hint = next(iter_hints(game, max_chain_links=SHORT_CHAIN_MAX_LINKS))
    assert capped.technique == "Finned X-Wing"
    assert capped.eliminations == ((6, 9),)


def test_capped_hints_fall_back_to_any_chain_length() -> None:
    """Show a long-chain hint rather than none when no short-chain step fits the board."""
    from unittest.mock import patch

    from sudoku.hints import Hint, iter_hints
    from sudoku.model import Game

    catalog: Catalog = Catalog(Path(__file__).resolve().parents[1] / "sudoku/data/catalog")
    puzzle: Puzzle | None = catalog["Expert"].find("53dbdeb14a09722e")
    assert puzzle is not None
    long_chain: Hint = Hint("XY-Chain", "Look", "Proved", (0,), eliminations=((0, 2),))
    calls: list[int | None] = []

    def fake_tiers(game: Game, max_chain_links: int | None) -> Iterator[Hint]:
        """Find nothing under a cap and one long chain without it."""
        calls.append(max_chain_links)
        if max_chain_links is None:
            yield long_chain

    with patch("sudoku.hints.tier_hints", side_effect=fake_tiers):
        assert list(iter_hints(Game(puzzle), max_chain_links=5)) == [long_chain]
    assert calls == [5, None]
