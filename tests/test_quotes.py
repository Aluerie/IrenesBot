# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tests for ``!quote``'s helpers."""

from __future__ import annotations

import datetime as dt

import pytest

from ext.personal import quotes
from shared import errors

ADDED_AT = dt.datetime(2026, 12, 7, 20, 30, tzinfo=dt.UTC)


@pytest.mark.parametrize(
    ("text", "cleaned"),
    [
        ("  what a play  ", "what a play"),
        ('"what a play"', "what a play"),
        ("“what a play”", "what a play"),
        ("«what a play»", "what a play"),
        ("\"'nested'\"", "nested"),
        ('he said "no" twice', 'he said "no" twice'),
    ],
)
def test_clean_quote(text: str, cleaned: str) -> None:
    assert quotes.clean_quote(text) == cleaned


@pytest.mark.parametrize("text", ["", "   ", '""', "x" * (quotes.MAX_QUOTE_LENGTH + 1)])
def test_clean_quote_rejects(text: str) -> None:
    with pytest.raises(errors.BadUserInputError):
        quotes.clean_quote(text)


def test_format_quote() -> None:
    row: quotes.QuoteRow = {"id": 12, "content": "what a play", "game": "Dota 2", "added_at": ADDED_AT}
    assert quotes.format_quote(row) == '💬 #12: "what a play" (Dota 2, 7 Dec 2026)'
    assert quotes.format_quote(row, matches=3) == '💬 #12: "what a play" (Dota 2, 7 Dec 2026) [1 of 3 matches]'


def test_format_quote_without_game() -> None:
    row: quotes.QuoteRow = {"id": 1, "content": "hi", "game": None, "added_at": ADDED_AT}
    assert quotes.format_quote(row) == '💬 #1: "hi" (7 Dec 2026)'


def test_longest_quote_fits_one_message() -> None:
    row: quotes.QuoteRow = {
        "id": 99999,
        "content": "x" * quotes.MAX_QUOTE_LENGTH,
        "game": "The Legend of Zelda: Tears of the Kingdom",
        "added_at": ADDED_AT,
    }
    assert len(quotes.format_quote(row, matches=999)) <= 500  # Twitch's message limit
