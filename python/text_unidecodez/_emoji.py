"""Operations on complete Unicode emoji sequences."""

import re

from . import _native
from ._data import load

_TOKEN = re.compile(r":[a-z0-9_]+:")
_TONES = dict.fromkeys(range(0x1F3FB, 0x1F400))


def emojize(txt: str) -> str:
    """Decode a known shortcode to its fully-qualified form. Keep unknown codes."""
    if not isinstance(txt, str):
        raise TypeError("expected a str")
    if ":" not in txt:
        return txt
    names = load("shortcodes")
    return _TOKEN.sub(lambda match: names.get(match[0], match[0]), txt)


def extract_emoji(txt: str) -> list[str]:
    return _native._scan(txt, 0)


def count_emoji(txt: str) -> int:
    return _native._scan(txt, 1)


def is_emoji(txt: str) -> bool:
    return _native._scan(txt, 2)


def remove_emoji(txt: str) -> str:
    return _native._convert(txt, 0, "?", 0, None, None, 3)


def strip_emoji_modifiers(txt: str) -> str:
    """Remove skin tone modifiers without removing joiners or selectors."""
    return str.translate(txt, _TONES)
