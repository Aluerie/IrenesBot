# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""A word-level Markov chain that makes up chat messages from the messages it learned."""

from __future__ import annotations

import random
import re
from collections import defaultdict
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable

__all__ = (
    "MarkovChain",
    "clean_for_markov",
)

type State = tuple[str, str]
"""The last two words: the chain picks the next word by them."""

END: Final = ""
"""Marks the end of a message among the next words. Never a word itself: words come from `str.split`."""
MIN_WORDS: Final = 2
"""Shorter messages teach the chain nothing: it needs two words to start and one to follow them."""
MAX_WORDS: Final = 30
"""Longest message the chain makes up, so it fits into a chat message and never loops forever."""
ATTEMPTS: Final = 20
"""How many times `generate` tries for a message that isn't a copy of a learned one before giving up."""

LINK_PATTERN: Final = re.compile(r"https?://|www\.|\w\.(?:com|tv|gg|ru|net|org|io|be|ly)\b", re.IGNORECASE)


def clean_for_markov(text: str, prefixes: Iterable[str]) -> str | None:
    """Return the message's text worth learning, or None if the whole message isn't.

    Commands (messages that start with a bot prefix) and messages with links are skipped.
    ``@mentions`` are cut out, so made-up messages never ping anybody.
    """
    text = text.strip()
    if not text or text.startswith(tuple(prefixes)) or LINK_PATTERN.search(text):
        return None
    words = [word for word in text.split() if not word.startswith("@")]
    if len(words) < MIN_WORDS:
        return None
    return " ".join(words)


class MarkovChain:
    """A second-order word Markov chain: each word is picked by the two words before it.

    Repeated transitions are stored repeatedly, so `random.choice` picks the next word weighted by how often chat
    used it. Messages are compared as given: emotes are case-sensitive, so the chain doesn't change case either.
    """

    def __init__(self) -> None:
        self.transitions: defaultdict[State, list[str]] = defaultdict(list)
        """Words that followed each pair of words, ``END`` included when the message ended there."""
        self.starts: list[State] = []
        """The first two words of every learned message."""
        self.learned: set[str] = set()
        """The learned messages, so the chain doesn't repeat one of them word for word."""

    def __len__(self) -> int:
        """Return how many different messages the chain learned."""
        return len(self.learned)

    def learn(self, text: str) -> None:
        """Learn a message: already cleaned with `clean_for_markov`."""
        words = text.split()
        if len(words) < MIN_WORDS:
            return
        self.learned.add(" ".join(words))
        self.starts.append((words[0], words[1]))
        for first, second, following in zip(words, words[1:], [*words[2:], END], strict=False):
            self.transitions[first, second].append(following)

    def _walk(self, state: State, rng: random.Random) -> str:
        words = list(state)
        while len(words) < MAX_WORDS:
            following = rng.choice(self.transitions[state])
            if following == END:
                break
            words.append(following)
            state = (state[1], following)
        return " ".join(words)

    def _seed_states(self, seed: str) -> list[State]:
        """Return the states to start from so the message has the word: its starts first, then anywhere in it."""
        folded = seed.casefold()
        starts = [state for state in self.starts if folded in {state[0].casefold(), state[1].casefold()}]
        if starts:
            return starts
        return [state for state in self.transitions if folded in {state[0].casefold(), state[1].casefold()}]

    def generate(self, seed: str | None = None, *, rng: random.Random | None = None) -> str | None:
        """Make up a message, with the ``seed`` word in it if given (case ignored).

        Returns
        -------
        str | None
            The message, or None if the chain doesn't know the seed word, or after `ATTEMPTS` tries ended up
            with copies of learned messages or too short ones.
        """
        rng = rng or random.Random()
        states = self.starts if seed is None else self._seed_states(seed)
        if not states:
            return None
        for _ in range(ATTEMPTS):
            message = self._walk(rng.choice(states), rng)
            if message not in self.learned and len(message.split()) > MIN_WORDS:
                return message
        return None
