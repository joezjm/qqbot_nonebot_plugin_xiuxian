"""The only accounts the end-to-end tests may act as.

Every journey and command sweep runs as one of these two players.  The runner
refuses any other id, and nothing in the tool creates accounts: these two were
registered once by hand and are reused, so test runs leave no new users behind.
"""

from __future__ import annotations

TEST_PLAYERS: tuple[str, ...] = ("681D98E2B6136177827108971F73CB3C", "0E9B340820F0C4A84A01BBB559843858")


def player(index: int = 1) -> str:
    """Player 1 is the main traveller; player 2 is the partner for interactions."""
    if not 1 <= index <= len(TEST_PLAYERS):
        raise ValueError(f"test player index must be 1..{len(TEST_PLAYERS)}, got {index}")
    return TEST_PLAYERS[index - 1]


def is_test_player(user_id: str) -> bool:
    return str(user_id) in TEST_PLAYERS
