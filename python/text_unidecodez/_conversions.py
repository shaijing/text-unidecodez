"""Selective conversions that leave unrelated Unicode characters untouched."""

import unicodedata as ud

from . import _native


def to_halfwidth(txt: str) -> str:
    return _native._translate(txt, "half")


def to_fullwidth(txt: str) -> str:
    return _native._translate(txt, "full")


def normalize_digits(txt: str) -> str:
    """Convert decimal digits, retaining numeric symbols such as fractions."""
    return _native._translate(txt, "digits")


def normalize_fractions(txt: str) -> str:
    return _native._translate(txt, "fraction")


def normalize_superscripts(txt: str) -> str:
    return _native._translate(txt, "super")


def normalize_subscripts(txt: str) -> str:
    return _native._translate(txt, "sub")


def normalize_math(txt: str) -> str:
    return _native._translate(txt, "font")


def normalize_circled(txt: str) -> str:
    return _native._translate(txt, "circle")


def normalize_roman(txt: str) -> str:
    return _native._translate(txt, "roman")


def expand_ligatures(txt: str) -> str:
    return _native._translate(txt, "ligatures")


def normalize_units(txt: str) -> str:
    return _native._translate(txt, "square")


def strip_diacritics(txt: str) -> str:
    decomposed = ud.normalize("NFD", txt)
    return ud.normalize("NFC", "".join(c for c in decomposed if not ud.combining(c)))


def casefold(txt: str) -> str:
    return str.casefold(txt)
