"""Operations on complete Unicode emoji sequences."""

from . import _native


def emojize(txt: str) -> str:
    """Decode known shortcodes to fully-qualified emoji and keep unknown codes."""
    return _native._translate(txt, "emojize")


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
    return _native._translate(txt, "strip_modifiers")
