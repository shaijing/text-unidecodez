"""Selective conversions that leave unrelated Unicode characters untouched."""

import re
import unicodedata as ud
from functools import cache

from ._data import load


@cache
def _table(name):
    return str.maketrans(load("translations")[name])


def to_halfwidth(txt: str) -> str:
    return str.translate(txt, _table("half"))


def to_fullwidth(txt: str) -> str:
    kana = load("translations")["kana"]
    txt = re.sub(r"[ｦ-ﾝ][ﾞﾟ]", lambda m: kana.get(m[0], m[0]), txt)
    return txt.translate(_table("full"))


def normalize_digits(txt: str) -> str:
    """Convert decimal digits, retaining numeric symbols such as fractions."""
    return str.translate(txt, _table("digits"))


def normalize_fractions(txt: str) -> str:
    return str.translate(txt, _table("fraction")).replace("⁄", "/")


def normalize_superscripts(txt: str) -> str:
    return str.translate(txt, _table("super"))


def normalize_subscripts(txt: str) -> str:
    return str.translate(txt, _table("sub"))


def normalize_math(txt: str) -> str:
    return str.translate(txt, _table("font"))


def normalize_circled(txt: str) -> str:
    return str.translate(txt, _table("circle"))


def normalize_roman(txt: str) -> str:
    return str.translate(txt, _table("roman"))


def expand_ligatures(txt: str) -> str:
    return str.translate(txt, _table("ligatures"))


def normalize_units(txt: str) -> str:
    return str.translate(txt, _table("square"))


def strip_diacritics(txt: str) -> str:
    decomposed = ud.normalize("NFD", txt)
    return ud.normalize("NFC", "".join(c for c in decomposed if not ud.combining(c)))


def casefold(txt: str) -> str:
    return str.casefold(txt)
