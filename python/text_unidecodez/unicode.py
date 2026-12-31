"""Character properties, names, encodings, graphemes and terminal width."""

import html
import re
from collections.abc import Iterable
from html.entities import codepoint2name

from . import _native, emoji

VERSION = "18.0.0"
__all__ = [
    "VERSION",
    "block",
    "detect_scripts",
    "display_width",
    "escape",
    "from_codepoints",
    "grapheme_len",
    "grapheme_slice",
    "graphemes",
    "html_escape",
    "html_unescape",
    "info",
    "lookup",
    "name",
    "script",
    "symbol_name",
    "to_codepoints",
    "unescape",
]


def _character(value):
    if isinstance(value, int):
        return chr(value)
    if not isinstance(value, str):
        raise TypeError("expected one character or an integer code point")
    if len(value) != 1:
        raise ValueError("expected exactly one character")
    return value


def name(char: str | int, default: str | None = None) -> str | None:
    name = _native._name(ord(_character(char)))
    return default if name is None else name


def lookup(name: str) -> str:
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


def escape(txt: str) -> str:
    return str.encode(txt, "unicode_escape").decode("ascii")


def unescape(txt: str) -> str:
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


def script(char: str | int) -> str:
    return _native._field(ord(_character(char)), 0)


def block(char: str | int) -> str:
    return _native._field(ord(_character(char)), 1)


def info(char: str | int) -> dict[str, str | int | bool | None]:
    c = _character(char)
    cp = ord(c)
    return {
        "character": c,
        "codepoint": f"U+{cp:04X}",
        "name": name(c),
        "category": _native._field(cp, 2),
        "script": _native._field(cp, 0),
        "block": _native._field(cp, 1),
        "east_asian_width": _native._field(cp, 3),
        "utf8_length": len(c.encode("utf8", "surrogatepass")),
        "utf16_length": 1 + (cp > 0xFFFF),
        "is_emoji": emoji.is_emoji(c),
    }


def detect_scripts(txt: str, *, include_common: bool = False) -> set[str]:
    scripts = {script(c) for c in set(txt)}
    return scripts if include_common else scripts - {"Common", "Inherited", "Unknown"}


def graphemes(txt: str) -> list[str]:
    return _native._scan(txt, 3)


def grapheme_len(txt: str) -> int:
    return _native._scan(txt, 4)


def grapheme_slice(
    txt: str, start: int | None = None, stop: int | None = None, step: int | None = None
) -> str:
    """Use Python slice semantics on complete extended grapheme clusters."""
    return "".join(graphemes(txt)[start:stop:step])


def display_width(txt: str, *, ambiguous: int = 1) -> int:
    """Sum estimated terminal columns. Controls have zero width."""
    if type(ambiguous) is not int or ambiguous not in (1, 2):
        raise ValueError("ambiguous must be 1 or 2")
    return _native._scan(txt, 5 if ambiguous == 1 else 6)


def symbol_name(symbol: str, lang: str = "en") -> str:
    """Prefer the CLDR short name, then the lowercase Unicode name."""
    if not isinstance(symbol, str):
        raise TypeError("expected a str")
    if len(symbol) != 1:
        return emoji.name(symbol, lang)
    if emoji._locale(lang) == "en" and symbol == "∞":
        return "infinity"
    if localized := emoji._localized(symbol, lang):
        return localized
    if canonical := name(symbol):
        return canonical.lower()
    raise ValueError("symbol has no known name")
