"""Selective Unicode text cleanup. Join controls are preserved by default."""

import re
import unicodedata as ud
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from . import _native
from ._conversions import normalize_digits, strip_diacritics, to_fullwidth, to_halfwidth
from ._emoji import remove_emoji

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


def normalize_newlines(txt: str) -> str:
    return _BREAKS.sub("\n", txt)


def normalize_whitespace(txt: str, *, keep_newlines: bool = False) -> str:
    if keep_newlines:
        return "\n".join(" ".join(line.split()) for line in normalize_newlines(txt).split("\n"))
    return " ".join(txt.split())


def normalize_quotes(txt: str) -> str:
    return str.translate(txt, _QUOTES)


def normalize_dashes(txt: str) -> str:
    return str.translate(txt, _DASHES)


def normalize_punctuation(txt: str) -> str:
    return str.translate(txt, _PUNCT)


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
class Cleaning:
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
            from . import demojize

            txt = demojize(txt)
        elif self.emoji == "remove":
            txt = remove_emoji(txt)
        if self.normalize:
            txt = ud.normalize(self.normalize, txt)
        if self.width:
            txt = to_halfwidth(txt) if self.width == "half" else to_fullwidth(txt)
        if self.digits:
            txt = normalize_digits(txt)
        if self.diacritics:
            txt = strip_diacritics(txt)
        if self.casefold:
            txt = txt.casefold()
        if self.punctuation:
            txt = normalize_punctuation(txt)
        if self.whitespace:
            txt = normalize_whitespace(txt, keep_newlines=self.whitespace == "lines")
        return txt


def clean_text(txt: str, **options) -> str:
    """Remove a leading BOM and controls by default. Other steps are opt-in."""
    options.setdefault("remove_bom", True)
    options.setdefault("remove_controls", True)
    return Cleaning(**options)(txt)
