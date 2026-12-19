# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Test Dota 2 features."""

import pytest
from src.ext.public.mmrbot.converter import extract_player_slot
from src.ext.public.mmrbot.live import fmt_game_time, fmt_lead
from steam.ext import dota2

from shared import errors

Hero = dota2.Hero

ALL_HEROES = list(Hero)
MATCH_1_HEROES = [
    Hero.Clockwerk,
    Hero.Grimstroke,
    Hero.NagaSiren,
    Hero.Tinker,
    Hero.PrimalBeast,
    Hero.QueenOfPain,
    Hero.TemplarAssassin,
    Hero.VengefulSpirit,
    Hero.Windranger,
    Hero.Magnus,
    Hero.PhantomAssassin,
    Hero.Kez,
    Hero.CrystalMaiden,
]


@pytest.mark.parametrize(
    ("argument", "expected_index"),
    [
        ("pa", 10),
        ("kEZ", 11),
        ("cm", 12),
        ("naga", 2),
        ("beast", 4),  # prefix of a word in "primal beast"
        ("templar", 6),
        ("phantom", 10),
        ("Queen of Pain", 5),
        ("qeen of pain", 5),  # typo
        ("spirit", 7),  # the only "... spirit" hero in the match
        ("vs", 7),  # Void Spirit shares the alias but isn't in the match
        ("blue", 0),
        ("7", 6),
    ],
)
def test_fuzzy_extract_hero_index(argument: str, expected_index: int) -> None:
    """Test whether `extract_player_slot` function returns expected values."""
    assert extract_player_slot(argument, MATCH_1_HEROES) == expected_index


def test_fuzzy_extract_color_not_in_match() -> None:
    """Test that a color of a slot past the players in the match gets named in the error."""
    with pytest.raises(errors.RespondWithError, match="There is no brown player"):
        extract_player_slot("brown", MATCH_1_HEROES[:5])


@pytest.mark.parametrize("argument", ["Xasthurize", "asdfgh", "kekw", "lol", "hello"])
def test_fuzzy_extract_rejects_gibberish(argument: str) -> None:
    """Test that words resembling no hero, i.e. a chatter's nickname, don't match some random hero."""
    with pytest.raises(errors.RespondWithError, match="didn't understand"):
        extract_player_slot(argument, MATCH_1_HEROES)


@pytest.mark.parametrize(("argument", "error"), [("puge", "Pudge is not in this match"), ("bex", "Bex & Bogg is not")])
def test_fuzzy_extract_hero_not_in_match(argument: str, error: str) -> None:
    """Test that a hero outside of the match gets named in the error."""
    with pytest.raises(errors.RespondWithError, match=error):
        extract_player_slot(argument, MATCH_1_HEROES)


@pytest.mark.parametrize(
    ("lead", "expected"),
    [(8100, "Radiant +8.1k"), (-1234, "Dire +1.2k"), (0, "even")],
)
def test_fmt_lead(lead: int, expected: str) -> None:
    assert fmt_lead(lead) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0, "0:00"), (65, "1:05"), (3725, "62:05"), (-30, "-0:30")],
)
def test_fmt_game_time(seconds: int, expected: str) -> None:
    assert fmt_game_time(seconds) == expected
