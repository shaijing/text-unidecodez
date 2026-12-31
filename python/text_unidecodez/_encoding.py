"""Conversions between characters, Unicode names, escape forms and HTML entities."""

import html
import re
import unicodedata as ud
from collections.abc import Iterable
from functools import cache
from html.entities import codepoint2name

from ._data import load


def character(value):
    if isinstance(value, int):
        return chr(value)
    if not isinstance(value, str):
        raise TypeError("expected one character or an integer code point")
    if len(value) != 1:
        raise ValueError("expected exactly one character")
    return value


def unicode_name(char: str | int, default: str | None = None) -> str | None:
    char = character(char)
    return ud.name(char, None) or load("names").get(char, default)


@cache
def _reverse_names():
    return {name: char for char, name in load("names").items()}


def unicode_lookup(name: str) -> str:
    upper = name.upper()
    try:
        return ud.lookup(upper)
    except KeyError:
        if upper in _reverse_names():
            return _reverse_names()[upper]
        raise


def to_codepoints(txt: str) -> list[str]:
    return [f"U+{ord(c):04X}" for c in txt]


def from_codepoints(points: Iterable[str | int]) -> str:
    if isinstance(points, (str, bytes)):
        raise TypeError("expected an iterable of integers or U+XXXX strings")
    chars = []
    for cp in points:
        if isinstance(cp, str):
            if not re.fullmatch(r"[Uu]\+[0-9a-fA-F]{1,6}", cp):
                raise ValueError(f"invalid code point {cp!r}")
            cp = int(cp.upper().removeprefix("U+"), 16)
        chars.append(chr(cp))
    return "".join(chars)


def unicode_escape(txt: str) -> str:
    return str.encode(txt, "unicode_escape").decode("ascii")


def unicode_unescape(txt: str) -> str:
    """Decode escape sequences while preserving literal non-ASCII input."""
    if not isinstance(txt, str):
        raise TypeError("expected a str")
    return txt.encode("ascii", "backslashreplace").decode("unicode_escape")


def html_escape(txt: str, *, quote: bool = True) -> str:
    """Use named HTML entities when available, keeping other text readable."""
    escaped = html.escape(txt, quote=quote)
    return "".join(
        f"&{codepoint2name[ord(c)]};" if ord(c) > 127 and ord(c) in codepoint2name else c
        for c in escaped
    )


def html_unescape(txt: str) -> str:
    return html.unescape(txt)
