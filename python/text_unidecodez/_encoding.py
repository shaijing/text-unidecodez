"""Conversions between characters, Unicode names, escape forms and HTML entities."""

import html
import re
from collections.abc import Iterable
from html.entities import codepoint2name

from . import _native


def character(value):
    if isinstance(value, int):
        return chr(value)
    if not isinstance(value, str):
        raise TypeError("expected one character or an integer code point")
    if len(value) != 1:
        raise ValueError("expected exactly one character")
    return value


def unicode_name(char: str | int, default: str | None = None) -> str | None:
    name = _native._name(ord(character(char)))
    return default if name is None else name


def unicode_lookup(name: str) -> str:
    char = _native._lookup(str.upper(name))
    if char is None:
        raise KeyError(name)
    return char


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
