"""Unicode text processing and transliteration for CPython."""

from . import clean, emoji, normalize, unicode
from ._core import Transliterator, UnidecodeError, slugify
from ._languages import TextProcessor, romanize
from ._native import unidecode, unidecode_batch

__version__ = "2.0.1"
__all__ = [
    "TextProcessor",
    "Transliterator",
    "UnidecodeError",
    "clean",
    "emoji",
    "normalize",
    "romanize",
    "slugify",
    "unicode",
    "unidecode",
    "unidecode_batch",
]
