# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Constants."""

# ruff: file-ignore[mixed-case-variable-in-class-scope]

from __future__ import annotations

from enum import StrEnum
from typing import Final

__all__ = (
    "MAX_MESSAGE_LENGTH",
    "BotsLowerName",
    "Bttv",
    "Ffz",
    "Global",
    "Logo",
    "LowerName",
    "Stv",
    "StvID",
    "UserID",
)

MAX_MESSAGE_LENGTH: Final = 500
"""Twitch rejects chat messages longer than this many characters."""


class UserID(StrEnum):
    """Known/special user IDs."""

    Irene = "180499648"  # @Irene_Adler__
    Bot = "1277023540"  # @IrenesBot
    Test = "1543411482"  # @IrenesTest

    # Not me
    Xas = "101998257"  # @Xasthurize


class LowerName(StrEnum):
    """Known/special user names."""

    Irene = "irene_adler__"


class Global(StrEnum):
    """Global emotes that are usable everywhere."""

    # Twitch Native ones
    D4Head = "4Head"  # idk let's think better name?
    CaitThinking = "CaitThinking"

    # BTTV
    monkaS = "monkaS"

    # FFZ
    # None - no good ones?..


class Bttv(StrEnum):
    """Some of BTTV emotes enabled on the channel."""

    DankG = "DankG"
    Offline = "Offline"
    peepoHey = "peepoHey"
    PogU = "PogU"
    Smoge = "Smoge"
    weirdChamp = "weirdChamp"


class Ffz(StrEnum):
    """Some of FFZ emotes enabled on the channel."""

    Weirdge = "Weirdge"
    monkaGIGA = "monkaGIGA"
    monkaGIGAGUN = "monkaGIGAGUN"
    monkaH = "monkaH"
    peepoPolice = "peepoPolice"
    peepoWTF = "peepoWTF"
    PepoG = "PepoG"
    sadKEK = "sadKEK"
    WTFF = "WTFF"


class Stv(StrEnum):
    """Some of 7TV emotes enabled on the channel."""

    actually = "actually"
    Adge = "Adge"
    ALERT = "ALERT"
    ApuBritish = "ApuBritish"
    AYAYA = "AYAYA"
    Boink = "Boink"
    buenoSuccess = "buenoSuccess"
    buenoFail = "buenoFail"
    Cinema = "Cinema"
    catFU = "catFU"
    classic = "classic"
    DankApprove = "DankApprove"
    dankFix = "dankFix"
    dankHey = "dankHey"
    DankL = "DankL"
    DankMods = "DankMods"
    DankDolmes = "DankDolmes"
    DANKHACKERMANS = "DANKHACKERMANS"
    dankJAM = "dankJAM"
    DankLurk = "DankLurk"
    DankReading = "DankReading"
    DankThink = "DankThink"
    Deadge = "Deadge"
    discord = "discord"
    DonkCrayon = "DonkCrayon"
    donkDetective = "donkDetective"
    donkHappy = "donkHappy"
    donkHey = "donkHey"
    donkJam = "donkJam"
    donkSad = "donkSad"
    Donki = "Donki"
    DonkPrime = "DonkPrime"
    ermtosis = "ermtosis"
    Erm = "Erm"
    EZdodge = "EZdodge"
    FeelsBingMan = "FeelsBingMan"
    FirstTimeChadder = "FirstTimeChadder"
    FirstTimeDentge = "FirstTimeDentge"
    forsenCD = "forsenCD"
    fridayNight = "fridayNight"
    gg = "gg"
    GroupScoots = "GroupScoots"
    hello = "hello"
    Hey = "Hey"
    heyinoticedyouhaveaprimegamingbadgenexttoyourname = "heyinoticedyouhaveaprimegamingbadgenexttoyourname"
    hi = "hi"
    How2Read = "How2Read"
    LastTimeChatter = "LastTimeChatter"
    OVERWORKING = "OVERWORKING"
    peepoAds = "peepoAds"
    peepoDapper = "peepoDapper"
    please = "please"
    plink = "plink"
    PogChampPepe = "PogChampPepe"
    POGCRAZY = "POGCRAZY"
    POLICE = "POLICE"
    science = "science"
    Speedge = "Speedge"
    Spotify = "Spotify"
    Timeloth = "Timeloth"
    yo = "yo"
    uuh = "uuh"
    uuhAcktshucally = "uuhAcktshucally"
    wickedchad = "wickedchad"
    widepeepoHappyRightHeart = "widepeepoHappyRightHeart"
    wow = "wow"
    UltraMad = "UltraMad"
    YouTube = "YouTube"


class BotsLowerName(StrEnum):
    """List of known bot names.

    Used to identify other bots' messages.
    Variable name is supposed to be their display name while
    the value is lowercase name for easier comparing.
    """

    # Invited to Irene's channel;
    IrenesTest = "irenestest"
    IrenesBot = "irenesbot"
    PotatBotat = "potatbotat"
    Supibot = "supibot"
    WizeBot = "wizebot"
    Sery_Bot = "sery_bot"

    # Not invited to Irene's channel currently;
    # d9kmmrbot = "9kmmrbot"
    # dotabod = "dotabod"
    # LolRankBot = "lolrankbot"
    # Moobot = "moobot"
    # Nightbot = "nightbot"
    # StreamLabs = "streamlabs"
    # Fossabot = "fossabot"
    # Streamelements = "streamelements"
    # poggSpin = "poggspin"  # https://bot.itsbr0dyy.dev/
    # KofiStreamBot = "kofistreambot"


class Logo(StrEnum):
    """Images for brands and logos."""

    Twitch = "https://cdn3.iconfinder.com/data/icons/social-messaging-ui-color-shapes-2-free/128/social-twitch-circle-512.png"


class StvID(StrEnum):
    """Some often used 7TV snowflakes."""

    IRENE_EMOTE_SET = "01FAQVCS500002EV4FV330P46A"
    IRENE = "01FAQVCS500002EV4FV330P46A"
    BOT = "01KFF67D46PJPD1S6DPFFT06E3"
    DOTA_HEROES_EMOTE_SET = "01JS1XW1PAAKP34984FDYZVDR7"
    """Dota 2 hero icons named after `Hero` enum names, plus rank medals and player slot colours."""
