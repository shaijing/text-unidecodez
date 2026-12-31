"""Selective conversions that leave unrelated Unicode characters untouched."""

import re
import unicodedata as ud
from typing import Literal

from . import _native

__all__ = [
    "casefold",
    "circled",
    "currency",
    "currency_code",
    "dashes",
    "digits",
    "fractions",
    "ligatures",
    "math",
    "newlines",
    "punctuation",
    "quotes",
    "roman",
    "strip_diacritics",
    "subscripts",
    "superscripts",
    "units",
    "whitespace",
    "width",
]

_QUOTES = str.maketrans({**dict.fromkeys("‘’‚‛‹›「」『』", "'"), **dict.fromkeys("“”„‟«»", '"')})
_DASHES = str.maketrans(dict.fromkeys("‐‑‒–—―−﹘﹣－", "-"))
_PUNCT = {
    **_QUOTES,
    **_DASHES,
    **str.maketrans("，。、；：？！【】（）《》", ",.,;:?![]()<>"),
    ord("…"): "...",
    ord("～"): "~",
    ord("·"): ".",
}
_BREAKS = re.compile(r"\r\n?|[\v\f\x85\u2028\u2029]")
_CURRENCIES = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "￥": "CNY",
    "₩": "KRW",
    "₹": "INR",
    "₽": "RUB",
    "₫": "VND",
    "₺": "TRY",
    "฿": "THB",
    "₱": "PHP",
    "₪": "ILS",
    "₴": "UAH",
    "₦": "NGN",
    "₿": "BTC",
    "₡": "CRC",
}


def width(txt: str, target: Literal["half", "full"]) -> str:
    """Convert fullwidth or halfwidth forms, including voiced kana pairs."""
    if target not in ("half", "full"):
        raise ValueError("target must be 'half' or 'full'")
    return _native._translate(txt, target)


def digits(txt: str) -> str:
    """Convert decimal digits, retaining numeric symbols such as fractions."""
    return _native._translate(txt, "digits")


def fractions(txt: str) -> str:
    return _native._translate(txt, "fraction")


def superscripts(txt: str) -> str:
    return _native._translate(txt, "super")


def subscripts(txt: str) -> str:
    return _native._translate(txt, "sub")


def math(txt: str) -> str:
    return _native._translate(txt, "font")


def circled(txt: str) -> str:
    return _native._translate(txt, "circle")


def roman(txt: str) -> str:
    return _native._translate(txt, "roman")


def ligatures(txt: str) -> str:
    return _native._translate(txt, "ligatures")


def units(txt: str) -> str:
    return _native._translate(txt, "square")


def strip_diacritics(txt: str) -> str:
    decomposed = ud.normalize("NFD", txt)
    return ud.normalize("NFC", "".join(c for c in decomposed if not ud.combining(c)))


def casefold(txt: str) -> str:
    return str.casefold(txt)


def newlines(txt: str) -> str:
    return _BREAKS.sub("\n", txt)


def whitespace(txt: str, *, keep_newlines: bool = False) -> str:
    if keep_newlines:
        return "\n".join(" ".join(line.split()) for line in newlines(txt).split("\n"))
    return " ".join(txt.split())


def quotes(txt: str) -> str:
    return str.translate(txt, _QUOTES)


def dashes(txt: str) -> str:
    return str.translate(txt, _DASHES)


def punctuation(txt: str) -> str:
    return str.translate(txt, _PUNCT)


_CURRENCY_TABLE = str.maketrans(_CURRENCIES)


def currency_code(symbol: str) -> str:
    """Return a conventional currency code. Ambiguous symbols use fixed defaults."""
    try:
        return _CURRENCIES[symbol]
    except KeyError:
        raise ValueError(f"unknown currency symbol {symbol!r}") from None


def currency(txt: str) -> str:
    return str.translate(txt, _CURRENCY_TABLE)
