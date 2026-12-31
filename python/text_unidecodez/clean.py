"""Selective Unicode text cleanup. Join controls are preserved by default."""

import unicodedata as ud
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from . import _native, emoji, normalize

__all__ = ["remove_bom", "remove_categories", "remove_controls", "remove_zero_width", "text"]

_ZERO_WIDTH = dict.fromkeys((0x200B, 0x2060, 0xFEFF))
_CONTROLS = dict.fromkeys([*range(32), *range(127, 160)])
_NONSPACE_CONTROLS = {cp: None for cp in _CONTROLS if cp not in (9, 10, 11, 12, 13, 133)}
_CATEGORIES = frozenset(
    [
        "Lu",
        "Ll",
        "Lt",
        "Lm",
        "Lo",
        "Mn",
        "Mc",
        "Me",
        "Nd",
        "Nl",
        "No",
        "Pc",
        "Pd",
        "Ps",
        "Pe",
        "Pi",
        "Pf",
        "Po",
        "Sm",
        "Sc",
        "Sk",
        "So",
        "Zs",
        "Zl",
        "Zp",
        "Cc",
        "Cf",
        "Cs",
        "Co",
        "Cn",
    ]
)


def remove_controls(txt: str, *, keep_whitespace: bool = True) -> str:
    return str.translate(txt, _NONSPACE_CONTROLS if keep_whitespace else _CONTROLS)


def remove_zero_width(txt: str, *, joiners: bool = False) -> str:
    txt = str.translate(txt, _ZERO_WIDTH)
    return txt.replace("\u200c", "").replace("\u200d", "") if joiners else txt


def remove_bom(txt: str) -> str:
    return txt.lstrip("\ufeff")


def remove_categories(txt: str, categories: str | Iterable[str]) -> str:
    codes = {categories} if isinstance(categories, str) else set(categories)
    if codes - _CATEGORIES - set("LMNPSZC"):
        raise ValueError("expected Unicode categories such as 'P' or 'Mn'")
    remove = {
        ord(c): None
        for c in set(txt)
        if (category := _native._field(ord(c), 2)) in codes or category[0] in codes
    }
    return str.translate(txt, remove)


@dataclass(frozen=True, slots=True, kw_only=True)
class _Cleaning:
    normalize: Literal["NFC", "NFD", "NFKC", "NFKD"] | None = None
    width: Literal["half", "full"] | None = None
    digits: Literal["ascii"] | None = None
    diacritics: Literal["strip"] | None = None
    emoji: Literal["preserve", "shortcode", "remove"] = "preserve"
    whitespace: Literal["normalize", "lines"] | None = None
    punctuation: Literal["ascii"] | None = None
    remove_controls: bool = False
    remove_zero_width: bool = False
    remove_bom: bool = False
    casefold: bool = False

    def __post_init__(self):
        for name, choices in (
            ("normalize", (None, "NFC", "NFD", "NFKC", "NFKD")),
            ("width", (None, "half", "full")),
            ("digits", (None, "ascii")),
            ("diacritics", (None, "strip")),
            ("emoji", ("preserve", "shortcode", "remove")),
            ("whitespace", (None, "normalize", "lines")),
            ("punctuation", (None, "ascii")),
        ):
            if getattr(self, name) not in choices:
                raise ValueError(f"{name} must be one of {choices}")
        for name in ("remove_controls", "remove_zero_width", "remove_bom", "casefold"):
            if type(getattr(self, name)) is not bool:
                raise TypeError(f"{name} must be bool")

    def __call__(self, txt: str) -> str:
        if not isinstance(txt, str):
            raise TypeError("expected a str")
        if self.remove_bom:
            txt = remove_bom(txt)
        if self.remove_controls:
            txt = remove_controls(txt)
        if self.remove_zero_width:
            txt = remove_zero_width(txt)
        if self.emoji == "shortcode":
            txt = emoji.to_shortcode(txt)
        elif self.emoji == "remove":
            txt = emoji.remove(txt)
        if self.normalize:
            txt = ud.normalize(self.normalize, txt)
        if self.width:
            txt = normalize.width(txt, self.width)
        if self.digits:
            txt = normalize.digits(txt)
        if self.diacritics:
            txt = normalize.strip_diacritics(txt)
        if self.casefold:
            txt = txt.casefold()
        if self.punctuation:
            txt = normalize.punctuation(txt)
        if self.whitespace:
            txt = normalize.whitespace(txt, keep_newlines=self.whitespace == "lines")
        return txt


def text(
    txt: str,
    *,
    normalize: Literal["NFC", "NFD", "NFKC", "NFKD"] | None = None,
    width: Literal["half", "full"] | None = None,
    digits: Literal["ascii"] | None = None,
    diacritics: Literal["strip"] | None = None,
    emoji: Literal["preserve", "shortcode", "remove"] = "preserve",
    whitespace: Literal["normalize", "lines"] | None = None,
    punctuation: Literal["ascii"] | None = None,
    remove_controls: bool = True,
    remove_zero_width: bool = False,
    remove_bom: bool = True,
    casefold: bool = False,
) -> str:
    """Remove a leading BOM and controls by default. Other steps are opt-in."""
    return _Cleaning(
        normalize=normalize,
        width=width,
        digits=digits,
        diacritics=diacritics,
        emoji=emoji,
        whitespace=whitespace,
        punctuation=punctuation,
        remove_controls=remove_controls,
        remove_zero_width=remove_zero_width,
        remove_bom=remove_bom,
        casefold=casefold,
    )(txt)
