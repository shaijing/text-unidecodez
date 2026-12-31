from collections.abc import Buffer, Iterable, Iterator, Mapping
from typing import Literal

from ._clean import clean_text as clean_text
from ._clean import normalize_dashes as normalize_dashes
from ._clean import normalize_newlines as normalize_newlines
from ._clean import normalize_punctuation as normalize_punctuation
from ._clean import normalize_quotes as normalize_quotes
from ._clean import normalize_whitespace as normalize_whitespace
from ._clean import remove_bom as remove_bom
from ._clean import remove_categories as remove_categories
from ._clean import remove_controls as remove_controls
from ._clean import remove_zero_width as remove_zero_width
from ._conversions import casefold as casefold
from ._conversions import expand_ligatures as expand_ligatures
from ._conversions import normalize_circled as normalize_circled
from ._conversions import normalize_digits as normalize_digits
from ._conversions import normalize_fractions as normalize_fractions
from ._conversions import normalize_math as normalize_math
from ._conversions import normalize_roman as normalize_roman
from ._conversions import normalize_subscripts as normalize_subscripts
from ._conversions import normalize_superscripts as normalize_superscripts
from ._conversions import normalize_units as normalize_units
from ._conversions import strip_diacritics as strip_diacritics
from ._conversions import to_fullwidth as to_fullwidth
from ._conversions import to_halfwidth as to_halfwidth
from ._emoji import count_emoji as count_emoji
from ._emoji import emojize as emojize
from ._emoji import extract_emoji as extract_emoji
from ._emoji import is_emoji as is_emoji
from ._emoji import remove_emoji as remove_emoji
from ._emoji import strip_emoji_modifiers as strip_emoji_modifiers
from ._encoding import from_codepoints as from_codepoints
from ._encoding import html_escape as html_escape
from ._encoding import html_unescape as html_unescape
from ._encoding import to_codepoints as to_codepoints
from ._encoding import unicode_escape as unicode_escape
from ._encoding import unicode_lookup as unicode_lookup
from ._encoding import unicode_name as unicode_name
from ._encoding import unicode_unescape as unicode_unescape
from ._languages import TextProcessor as TextProcessor
from ._languages import currency_code as currency_code
from ._languages import greek_letter_names as greek_letter_names
from ._languages import hangul_to_roman as hangul_to_roman
from ._languages import kana_to_romaji as kana_to_romaji
from ._languages import normalize_currency as normalize_currency
from ._languages import pinyin as pinyin
from ._languages import romanize as romanize
from ._names import NAME_LANGUAGES as NAME_LANGUAGES
from ._names import emoji_name as emoji_name
from ._names import symbol_name as symbol_name
from ._properties import UNICODE_VERSION as UNICODE_VERSION
from ._properties import detect_scripts as detect_scripts
from ._properties import display_width as display_width
from ._properties import grapheme_len as grapheme_len
from ._properties import grapheme_slice as grapheme_slice
from ._properties import graphemes as graphemes
from ._properties import is_arabic as is_arabic
from ._properties import is_cyrillic as is_cyrillic
from ._properties import is_greek as is_greek
from ._properties import is_han as is_han
from ._properties import is_hangul as is_hangul
from ._properties import is_hiragana as is_hiragana
from ._properties import is_katakana as is_katakana
from ._properties import is_latin as is_latin
from ._properties import unicode_block as unicode_block
from ._properties import unicode_info as unicode_info
from ._properties import unicode_script as unicode_script

__version__: str
type _Errors = Literal["compat", "ignore", "replace", "preserve", "strict"]
type _Form = Literal["NFC", "NFD", "NFKC", "NFKD"] | None
type _Offsets = tuple[str, list[tuple[int, int]]]

class UnidecodeError(UnicodeEncodeError):
    @property
    def index(self) -> int: ...

def demojize(txt: str) -> str: ...
def unidecode(
    txt: str,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> str: ...
def lookup(
    char: str | int,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> str: ...
def unidecode_len(
    txt: str,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> int: ...
def unidecode_bytes(
    txt: str,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> bytes: ...
def unidecode_into(
    txt: str,
    buffer: Buffer,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> int: ...
def unidecode_with_offsets(
    txt: str,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> _Offsets: ...
def unidecode_iter(
    texts: Iterable[str],
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> Iterator[str]: ...
def unidecode_batch(
    texts: Iterable[str],
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
    workers: int = ...,
) -> list[str]: ...
def unidecode_batches(
    texts: Iterable[str],
    batch_size: int = ...,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
    workers: int = ...,
) -> Iterator[list[str]]: ...
def slugify(
    txt: str,
    *,
    separator: str = ...,
    lowercase: bool = ...,
    max_length: int | None = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
    errors: _Errors = ...,
    replacement: str = ...,
) -> str: ...
def main() -> None: ...

class Transliterator:
    def __init__(
        self,
        mapping: Mapping[str, str] | None = ...,
        dictionary: Mapping[str, str] | None = ...,
        *,
        errors: _Errors = ...,
        replacement: str = ...,
        normalize: _Form = ...,
        emoji: bool = ...,
    ) -> None: ...
    def __call__(self, txt: str) -> str: ...
    def lookup(self, char: str | int) -> str: ...
    def length(self, txt: str) -> int: ...
    def bytes(self, txt: str) -> bytes: ...
    def into(self, txt: str, buffer: Buffer) -> int: ...
    def iter(self, texts: Iterable[str]) -> Iterator[str]: ...
    def batch(self, texts: Iterable[str], *, workers: int = ...) -> list[str]: ...
    def with_offsets(self, txt: str) -> _Offsets: ...
    def slugify(
        self, txt: str, *, separator: str = ..., lowercase: bool = ..., max_length: int | None = ...
    ) -> str: ...
