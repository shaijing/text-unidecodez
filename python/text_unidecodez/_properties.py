"""Script, block, general category and East Asian width from Unicode 18.0."""

from . import _native
from ._data import load
from ._emoji import is_emoji
from ._encoding import character, unicode_name

UNICODE_VERSION = "18.0.0"


def _fields(c):
    return load("properties")[_native._property_id(ord(c))]


def unicode_script(char: str | int) -> str:
    return _fields(character(char))[0]


def unicode_block(char: str | int) -> str:
    return _fields(character(char))[1]


def unicode_info(char: str | int) -> dict[str, str | int | bool | None]:
    c = character(char)
    script, block, category, width = _fields(c)
    return {
        "character": c,
        "codepoint": f"U+{ord(c):04X}",
        "name": unicode_name(c),
        "category": category,
        "script": script,
        "block": block,
        "east_asian_width": width,
        "utf8_length": len(c.encode("utf8", "surrogatepass")),
        "utf16_length": 1 + (ord(c) > 0xFFFF),
        "is_emoji": is_emoji(c),
    }


def detect_scripts(txt: str, *, include_common: bool = False) -> set[str]:
    scripts = {unicode_script(c) for c in set(txt)}
    return scripts if include_common else scripts - {"Common", "Inherited", "Unknown"}


def is_han(char: str | int) -> bool:
    return unicode_script(char) == "Han"


def is_latin(char: str | int) -> bool:
    return unicode_script(char) == "Latin"


def is_greek(char: str | int) -> bool:
    return unicode_script(char) == "Greek"


def is_cyrillic(char: str | int) -> bool:
    return unicode_script(char) == "Cyrillic"


def is_arabic(char: str | int) -> bool:
    return unicode_script(char) == "Arabic"


def is_hiragana(char: str | int) -> bool:
    return unicode_script(char) == "Hiragana"


def is_katakana(char: str | int) -> bool:
    return unicode_script(char) == "Katakana"


def is_hangul(char: str | int) -> bool:
    return unicode_script(char) == "Hangul"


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
