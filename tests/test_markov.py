# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Test the Markov chain behind ``!chatsays``."""

from __future__ import annotations

import random

from utils.markov import MAX_WORDS, MarkovChain, clean_for_markov

PREFIXES = ("!", "?", "$")


def test_clean_for_markov_skips_commands_links_and_short_messages() -> None:
    assert clean_for_markov("!quote add what a play", PREFIXES) is None
    assert clean_for_markov("look at https://example.com wow", PREFIXES) is None
    assert clean_for_markov("go to twitch.tv now", PREFIXES) is None
    assert clean_for_markov("Erm", PREFIXES) is None


def test_clean_for_markov_cuts_out_mentions() -> None:
    """Made-up messages must never ping anybody."""
    assert clean_for_markov("@Irene_Adler__ what a play Erm", PREFIXES) == "what a play Erm"
    assert clean_for_markov("@somebody hi", PREFIXES) is None


def chain_of(*messages: str) -> MarkovChain:
    chain = MarkovChain()
    for message in messages:
        chain.learn(message)
    return chain


def test_generate_never_repeats_a_learned_message() -> None:
    """With one path through the chain, the only message it could make up is a copy: so it makes none."""
    assert chain_of("what a play by Irene").generate(rng=random.Random(1)) is None


def test_generate_mixes_learned_messages() -> None:
    chain = chain_of("what a play by Irene today", "a play by the enemy team Erm")
    rng = random.Random(0)
    made_up = {chain.generate(rng=rng) for _ in range(30)} - {None}
    assert made_up <= {"what a play by the enemy team Erm", "a play by Irene today"}
    assert made_up


def test_generate_with_a_seed_word_ignores_case() -> None:
    chain = chain_of("what a play by Irene today", "a play by the enemy team Erm")
    message = chain.generate("ENEMY", rng=random.Random(0))
    assert message is not None
    assert "enemy" in message.split()
    assert chain.generate("unknownword") is None


def test_generate_stops_at_max_words() -> None:
    """A loop in the chain ("la la la ...") stops at `MAX_WORDS` words."""
    message = chain_of("la la la la la la end").generate(rng=random.Random(0))
    assert message is not None
    assert len(message.split()) <= MAX_WORDS
