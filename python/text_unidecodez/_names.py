"""Localized CLDR short names. Only load the requested locale and any fallback."""

from ._data import load
from ._emoji import is_emoji
from ._encoding import unicode_name

NAME_LANGUAGES = ("en", "zh", "zh-Hant", "ja", "ko", "fr", "de", "es", "it", "pt", "ru", "ar", "hi")


def _locale(lang):
    parts = lang.lower().replace("_", "-").split("-")
    language = parts[0]
    if language == "zh" and set(parts) & {"hant", "tw", "hk", "mo"}:
        return "zh_Hant"
    if language not in NAME_LANGUAGES:
        raise ValueError(f"unsupported language {lang!r}")
    return language


def _localized(glyph, lang):
    key = glyph.replace("\ufe0f", "")
    return load("labels_" + _locale(lang)).get(key) or load("labels_en").get(key)


def emoji_name(glyph: str, lang: str = "en") -> str:
    """Return the localized name of exactly one recognized sequence."""
    if not is_emoji(glyph):
        raise ValueError("expected one emoji sequence")
    name = _localized(glyph, lang)
    if name:
        return name
    from . import demojize

    return demojize(glyph).strip(":").replace("_", " ")


def symbol_name(symbol: str, lang: str = "en") -> str:
    """Prefer the CLDR short name, then the lowercase Unicode name."""
    if not isinstance(symbol, str):
        raise TypeError("expected a str")
    if len(symbol) != 1:
        return emoji_name(symbol, lang)
    if _locale(lang) == "en" and symbol == "∞":
        return "infinity"
    if name := _localized(symbol, lang):
        return name
    if name := unicode_name(symbol):
        return name.lower()
    raise ValueError("symbol has no known name")
