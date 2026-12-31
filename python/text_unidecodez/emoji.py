"""Operations on complete Unicode emoji sequences."""

from . import _native

__all__ = [
    "LANGUAGES",
    "count",
    "extract",
    "from_shortcode",
    "is_emoji",
    "name",
    "remove",
    "strip_modifiers",
    "to_shortcode",
]


def to_shortcode(txt: str) -> str:
    """Replace emoji sequences with English shortcodes, preserving all other text."""
    return _native._convert(txt, 0, "?", 0, None, None, 2)


def from_shortcode(txt: str) -> str:
    """Decode known shortcodes to fully-qualified emoji and keep unknown codes."""
    return _native._translate(txt, "emojize")


def extract(txt: str) -> list[str]:
    return _native._scan(txt, 0)


def count(txt: str) -> int:
    return _native._scan(txt, 1)


def is_emoji(txt: str) -> bool:
    return _native._scan(txt, 2)


def remove(txt: str) -> str:
    return _native._convert(txt, 0, "?", 0, None, None, 3)


def strip_modifiers(txt: str) -> str:
    """Remove skin tone modifiers without removing joiners or selectors."""
    return _native._translate(txt, "strip_modifiers")


LANGUAGES = ("en", "zh", "zh-Hant", "ja", "ko", "fr", "de", "es", "it", "pt", "ru", "ar", "hi")


def _locale(lang):
    parts = lang.lower().replace("_", "-").split("-")
    language = parts[0]
    if language == "zh" and set(parts) & {"hant", "tw", "hk", "mo"}:
        return "zh-Hant"
    if language not in LANGUAGES:
        raise ValueError(f"unsupported language {lang!r}")
    return language


def _localized(glyph, lang):
    return _native._label(glyph, LANGUAGES.index(_locale(lang)))


def name(glyph: str, lang: str = "en") -> str:
    """Return the localized name of exactly one recognized sequence."""
    if not is_emoji(glyph):
        raise ValueError("expected one emoji sequence")
    name = _localized(glyph, lang)
    if name:
        return name
    return to_shortcode(glyph).strip(":").replace("_", " ")
