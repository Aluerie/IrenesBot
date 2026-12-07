# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Unit conversions for chat, e.g. ``5 km to mi`` or ``20 c to f``."""

from __future__ import annotations

import re
from typing import Final, NamedTuple

from shared import errors

__all__ = (
    "Conversion",
    "Unit",
    "convert",
    "find_unit",
    "parse_amount",
    "parse_conversion",
)


class Unit(NamedTuple):
    """A unit: ``value * factor + offset`` is the value in its dimension's base unit."""

    symbol: str
    dimension: str
    factor: float
    offset: float = 0.0


class Conversion(NamedTuple):
    """What a chatter asked to convert: ``amount`` of ``source`` into ``target`` (both unit names as typed)."""

    amount: float
    source: str
    target: str


_UNITS: Final[list[tuple[Unit, tuple[str, ...]]]] = [
    # length, base: metre
    (Unit("mm", "length", 0.001), ("millimeter", "millimeters", "millimetre", "millimetres")),
    (Unit("cm", "length", 0.01), ("centimeter", "centimeters", "centimetre", "centimetres")),
    (Unit("m", "length", 1), ("meter", "meters", "metre", "metres")),
    (Unit("km", "length", 1000), ("kilometer", "kilometers", "kilometre", "kilometres")),
    (Unit("in", "length", 0.0254), ("inch", "inches", '"')),
    (Unit("ft", "length", 0.3048), ("foot", "feet", "'")),
    (Unit("yd", "length", 0.9144), ("yard", "yards")),
    (Unit("mi", "length", 1609.344), ("mile", "miles")),
    (Unit("nmi", "length", 1852), ("nautical mile", "nautical miles")),
    # mass, base: kilogram
    (Unit("mg", "mass", 1e-6), ("milligram", "milligrams")),
    (Unit("g", "mass", 0.001), ("gram", "grams")),
    (Unit("kg", "mass", 1), ("kilogram", "kilograms", "kilo", "kilos")),
    (Unit("t", "mass", 1000), ("tonne", "tonnes", "ton", "tons")),
    (Unit("oz", "mass", 0.028349523125), ("ounce", "ounces")),
    (Unit("lb", "mass", 0.45359237), ("lbs", "pound", "pounds")),
    (Unit("st", "mass", 6.35029318), ("stone", "stones")),
    # volume, base: litre
    (Unit("ml", "volume", 0.001), ("milliliter", "milliliters", "millilitre", "millilitres")),
    (Unit("l", "volume", 1), ("liter", "liters", "litre", "litres")),
    (Unit("tsp", "volume", 0.00492892159375), ("teaspoon", "teaspoons")),
    (Unit("tbsp", "volume", 0.01478676478125), ("tablespoon", "tablespoons")),
    (Unit("fl oz", "volume", 0.0295735295625), ("floz", "fluid ounce", "fluid ounces")),
    (Unit("cup", "volume", 0.2365882365), ("cups",)),
    (Unit("pt", "volume", 0.473176473), ("pint", "pints")),
    (Unit("qt", "volume", 0.946352946), ("quart", "quarts")),
    (Unit("gal", "volume", 3.785411784), ("gallon", "gallons")),
    # speed, base: metre per second
    (Unit("m/s", "speed", 1), ("mps",)),
    (Unit("km/h", "speed", 1 / 3.6), ("kmh", "kph", "kmph")),
    (Unit("mph", "speed", 0.44704), ("mi/h",)),
    (Unit("kn", "speed", 1852 / 3600), ("knot", "knots", "kt")),
    # temperature, base: kelvin
    (Unit("°C", "temperature", 1, 273.15), ("c", "celsius", "degc")),
    (Unit("°F", "temperature", 5 / 9, 273.15 - 32 * 5 / 9), ("f", "fahrenheit", "degf")),
    (Unit("K", "temperature", 1), ("kelvin", "kelvins")),
    # data, base: byte
    (Unit("B", "data", 1), ("byte", "bytes")),
    (Unit("KB", "data", 1e3), ("kilobyte", "kilobytes")),
    (Unit("MB", "data", 1e6), ("megabyte", "megabytes")),
    (Unit("GB", "data", 1e9), ("gigabyte", "gigabytes")),
    (Unit("TB", "data", 1e12), ("terabyte", "terabytes")),
    (Unit("KiB", "data", 2**10), ("kibibyte", "kibibytes")),
    (Unit("MiB", "data", 2**20), ("mebibyte", "mebibytes")),
    (Unit("GiB", "data", 2**30), ("gibibyte", "gibibytes")),
    (Unit("TiB", "data", 2**40), ("tebibyte", "tebibytes")),
    # time, base: second
    (Unit("ms", "time", 0.001), ("millisecond", "milliseconds")),
    (Unit("s", "time", 1), ("sec", "secs", "second", "seconds")),
    (Unit("min", "time", 60), ("mins", "minute", "minutes")),
    (Unit("h", "time", 3600), ("hr", "hrs", "hour", "hours")),
    (Unit("day", "time", 86400), ("d", "days")),
    (Unit("week", "time", 604800), ("w", "wk", "weeks")),
    (Unit("year", "time", 31557600), ("y", "yr", "yrs", "years")),
]
UNITS: Final[dict[str, Unit]] = {name: unit for unit, aliases in _UNITS for name in (unit.symbol.lower(), *aliases)}
"""Every unit by its lowercase symbol and its other names."""

CONVERSION_PATTERN: Final = re.compile(
    r"(?P<amount>[-+]?[\d.,]+(?:e[-+]?\d+)?)\s*(?P<source>.+?)\s+(?:to|in|into|->|=)\s+(?P<target>.+)",
    re.IGNORECASE,
)
THOUSANDS: Final = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
"""Amounts like ``1,000,000`` or ``1,234.5``, where commas separate thousands."""


def find_unit(name: str) -> Unit | None:
    """Find a unit by its symbol or name, e.g. ``km``, ``Kilometres`` or ``°C``."""
    key = " ".join(name.lower().split()).removeprefix("°").removeprefix("deg ")
    return UNITS.get(key) or UNITS.get(name.strip().lower())


def parse_amount(text: str) -> float:
    """Parse a number typed in chat: ``1.5``, ``1,5`` (a decimal comma) or ``1,000`` (thousands).

    Raises
    ------
    errors.BadUserInputError
        If ``text`` isn't a number.
    """
    if THOUSANDS.fullmatch(text.lstrip("+-")):
        text = text.replace(",", "")
    elif text.count(",") == 1 and "." not in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        msg = f'"{text}" isn\'t a number.'
        raise errors.BadUserInputError(msg) from None


def parse_conversion(text: str) -> Conversion:
    """Parse ``<amount> <unit> to <unit>``, e.g. ``5 km to mi``, ``5km in miles`` or ``100 usd to eur``.

    Raises
    ------
    errors.BadUserInputError
        If ``text`` doesn't look like a conversion.
    """
    match = CONVERSION_PATTERN.fullmatch(text.strip())
    if match is None:
        msg = 'Usage: "!convert <amount> <unit> to <unit>", e.g. "!convert 5 km to mi" or "!convert 100 usd to eur".'
        raise errors.BadUserInputError(msg)
    return Conversion(parse_amount(match["amount"]), match["source"].strip(), match["target"].strip())


def convert(amount: float, source: Unit, target: Unit) -> float:
    """Convert ``amount`` from one unit into another of the same dimension.

    Raises
    ------
    errors.BadUserInputError
        If the units measure different things, e.g. length and mass.
    """
    if source.dimension != target.dimension:
        msg = f"Can't convert {source.dimension} ({source.symbol}) into {target.dimension} ({target.symbol})."
        raise errors.BadUserInputError(msg)
    return (amount * source.factor + source.offset - target.offset) / target.factor
