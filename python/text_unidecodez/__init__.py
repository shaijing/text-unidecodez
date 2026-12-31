"""Unicode transliteration with native single and batch conversion."""

from collections import namedtuple
from itertools import batched
from unicodedata import combining
from unicodedata import normalize as _normalize

from . import _native
from ._clean import (
    clean_text,
    normalize_dashes,
    normalize_newlines,
    normalize_punctuation,
    normalize_quotes,
    normalize_whitespace,
    remove_bom,
    remove_categories,
    remove_controls,
    remove_zero_width,
)
from ._conversions import (
    casefold,
    expand_ligatures,
    normalize_circled,
    normalize_digits,
    normalize_fractions,
    normalize_math,
    normalize_roman,
    normalize_subscripts,
    normalize_superscripts,
    normalize_units,
    strip_diacritics,
    to_fullwidth,
    to_halfwidth,
)
from ._emoji import (
    count_emoji,
    emojize,
    extract_emoji,
    is_emoji,
    remove_emoji,
    strip_emoji_modifiers,
)
from ._encoding import (
    from_codepoints,
    html_escape,
    html_unescape,
    to_codepoints,
    unicode_escape,
    unicode_lookup,
    unicode_name,
    unicode_unescape,
)
from ._languages import (
    TextProcessor,
    currency_code,
    greek_letter_names,
    hangul_to_roman,
    kana_to_romaji,
    normalize_currency,
    pinyin,
    romanize,
)
from ._names import NAME_LANGUAGES, emoji_name, symbol_name
from ._native import unidecode, unidecode_batch
from ._properties import (
    UNICODE_VERSION,
    detect_scripts,
    display_width,
    grapheme_len,
    grapheme_slice,
    graphemes,
    is_arabic,
    is_cyrillic,
    is_greek,
    is_han,
    is_hangul,
    is_hiragana,
    is_katakana,
    is_latin,
    unicode_block,
    unicode_info,
    unicode_script,
)

__version__ = "2.0.0"
__all__ = [
    "NAME_LANGUAGES",
    "UNICODE_VERSION",
    "TextProcessor",
    "Transliterator",
    "UnidecodeError",
    "casefold",
    "clean_text",
    "count_emoji",
    "currency_code",
    "demojize",
    "detect_scripts",
    "display_width",
    "emoji_name",
    "emojize",
    "expand_ligatures",
    "extract_emoji",
    "from_codepoints",
    "grapheme_len",
    "grapheme_slice",
    "graphemes",
    "greek_letter_names",
    "hangul_to_roman",
    "html_escape",
    "html_unescape",
    "is_arabic",
    "is_cyrillic",
    "is_emoji",
    "is_greek",
    "is_han",
    "is_hangul",
    "is_hiragana",
    "is_katakana",
    "is_latin",
    "kana_to_romaji",
    "lookup",
    "normalize_circled",
    "normalize_currency",
    "normalize_dashes",
    "normalize_digits",
    "normalize_fractions",
    "normalize_math",
    "normalize_newlines",
    "normalize_punctuation",
    "normalize_quotes",
    "normalize_roman",
    "normalize_subscripts",
    "normalize_superscripts",
    "normalize_units",
    "normalize_whitespace",
    "pinyin",
    "remove_bom",
    "remove_categories",
    "remove_controls",
    "remove_emoji",
    "remove_zero_width",
    "romanize",
    "slugify",
    "strip_diacritics",
    "strip_emoji_modifiers",
    "symbol_name",
    "to_codepoints",
    "to_fullwidth",
    "to_halfwidth",
    "unicode_block",
    "unicode_escape",
    "unicode_info",
    "unicode_lookup",
    "unicode_name",
    "unicode_script",
    "unicode_unescape",
    "unidecode",
    "unidecode_batch",
    "unidecode_batches",
    "unidecode_bytes",
    "unidecode_into",
    "unidecode_iter",
    "unidecode_len",
    "unidecode_with_offsets",
]

_POLICIES = ("compat", "ignore", "replace", "preserve", "strict")
_TEXT, _LENGTH, _BYTES, _INTO, _OFFSETS, _EMOJI_LOOKUP = range(6)
_EMOJI_ONLY = 2
_Options = namedtuple("_Options", "policy replacement form dictionary emoji")


class UnidecodeError(UnicodeEncodeError):
    """A character has no mapping under the strict policy."""

    @property
    def index(self):
        return self.start


def _options(errors, replacement, normalize, emoji):
    if not isinstance(errors, str) or errors not in _POLICIES:
        raise ValueError(f"errors must be one of {_POLICIES}")
    if not isinstance(replacement, str):
        raise TypeError("replacement must be a str")
    if normalize not in (None, "NFC", "NFD", "NFKC", "NFKD"):
        raise ValueError("normalize must be None, NFC, NFD, NFKC or NFKD")
    if type(emoji) is not bool:
        raise TypeError("emoji must be bool")
    return _Options(_POLICIES.index(errors), replacement, normalize, None, emoji)


def _owners(text, form):
    """Label decomposed characters, preserving canonical combining order."""
    marks = []
    for index, char in enumerate(text):
        for part in _normalize(form, char):
            order = combining(part)
            if order:
                marks.append((order, index))
            else:
                yield from (i for _, i in sorted(marks))
                marks.clear()
                yield index
    yield from (i for _, i in sorted(marks))


def _original_spans(original, normalized, form, spans):
    # Both strings have the same ordered decomposition. A composed character
    # can cover multiple source positions, and one ligature can expand to many.
    decomposition = "NFKD" if form.startswith("NFK") else "NFD"
    result = [None] * len(original)
    for src, dst in zip(
        _owners(original, decomposition), _owners(normalized, decomposition), strict=True
    ):
        start, end = spans[dst]
        if (old := result[src]) is not None:
            start, end = min(start, old[0]), max(end, old[1])
        result[src] = (start, end)
    return result


def _convert(txt, options, mode=_TEXT, buffer=None):
    original = txt
    if options.form:
        txt = _normalize(options.form, txt)
    if mode == _TEXT and options.policy == 0 and options.dictionary is None and not options.emoji:
        return unidecode(txt)
    try:
        result = _native._convert(
            txt,
            options.policy,
            options.replacement,
            mode,
            buffer,
            options.dictionary,
            options.emoji,
        )
    except UnicodeEncodeError as exc:
        raise UnidecodeError(*exc.args) from None
    if mode == _OFFSETS and txt is not original:
        value, spans = result
        return value, _original_spans(original, txt, options.form, spans)
    return result


def _configured_unidecode(txt, *, errors="compat", replacement="?", normalize=None, emoji=False):
    return _convert(txt, _options(errors, replacement, normalize, emoji))


def demojize(txt):
    """Replace Unicode emoji sequences with English shortcodes, preserving all other text."""
    return _native._convert(txt, 0, "?", _TEXT, None, None, _EMOJI_ONLY)


def _lookup(char, options):
    if isinstance(char, int):
        char = chr(char)
    if not isinstance(char, str):
        raise TypeError("expected a character or integer code point")
    if options.emoji and len(char) > 1:
        return _convert(char, options, _EMOJI_LOOKUP)
    if len(char) != 1:
        raise ValueError("lookup requires one character")
    return _convert(char, options)


def lookup(char, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Look up a code point or, with emoji=True, one emoji sequence."""
    return _lookup(char, _options(errors, replacement, normalize, emoji))


def unidecode_len(txt, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Count output characters without building the result."""
    return _convert(txt, _options(errors, replacement, normalize, emoji), _LENGTH)


def unidecode_bytes(txt, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Return UTF-8 bytes, retaining isolated surrogates with surrogatepass."""
    return _convert(txt, _options(errors, replacement, normalize, emoji), _BYTES)


def unidecode_into(txt, buffer, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Write into a writable contiguous buffer and return the byte count."""
    return _convert(txt, _options(errors, replacement, normalize, emoji), _INTO, buffer)


def unidecode_with_offsets(txt, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Return the text and a half-open output span per original code point."""
    return _convert(txt, _options(errors, replacement, normalize, emoji), _OFFSETS)


def _check_texts(texts):
    if isinstance(texts, (str, bytes, bytearray)):
        raise TypeError("expected an iterable of strings")


def unidecode_iter(texts, *, errors="compat", replacement="?", normalize=None, emoji=False):
    """Convert lazily, consuming one input per result."""
    _check_texts(texts)
    options = _options(errors, replacement, normalize, emoji)
    if options.policy == 0 and not normalize and not emoji:
        return map(unidecode, texts)
    return (_convert(text, options) for text in texts)


def _check_workers(workers):
    if type(workers) is not int or not 1 <= workers <= 32:
        raise ValueError("workers must be an integer from 1 to 32")


def _batch(texts, options, workers):
    _check_texts(texts)
    _check_workers(workers)
    if workers == 1:
        if (
            options.policy == 0
            and options.dictionary is None
            and not options.form
            and not options.emoji
        ):
            return unidecode_batch(texts)
        return [_convert(text, options) for text in texts]
    if options.form:
        texts = (_normalize(options.form, text) for text in texts)
    results = []
    for chunk in batched(texts, 4096):
        try:
            results.extend(
                _native._parallel(
                    chunk,
                    options.policy,
                    options.replacement,
                    options.dictionary,
                    workers,
                    options.emoji,
                )
            )
        except UnicodeEncodeError as exc:
            raise UnidecodeError(*exc.args) from None
    return results


def _configured_batch(
    texts, *, errors="compat", replacement="?", normalize=None, workers=1, emoji=False
):
    return _batch(texts, _options(errors, replacement, normalize, emoji), workers)


def unidecode_batches(
    texts,
    batch_size=4096,
    *,
    errors="compat",
    replacement="?",
    normalize=None,
    workers=1,
    emoji=False,
):
    """Yield lists of at most batch_size results."""
    _check_texts(texts)
    _check_workers(workers)
    options = _options(errors, replacement, normalize, emoji)
    return (_batch(chunk, options, workers) for chunk in batched(texts, batch_size))


def _slug(text, separator, lowercase, max_length):
    if not isinstance(separator, str) or not separator.isascii():
        raise ValueError("separator must be an ASCII string")
    if type(lowercase) is not bool:
        raise TypeError("lowercase must be bool")
    if max_length is None:
        import sys

        max_length = sys.maxsize
    if type(max_length) is not int or max_length < 0:
        raise ValueError("max_length must be a non-negative integer or None")
    return _native._slugify(text, separator, lowercase, max_length)


def slugify(
    txt,
    *,
    separator="-",
    lowercase=True,
    max_length=None,
    normalize="NFKC",
    errors="ignore",
    replacement="?",
    emoji=False,
):
    """Transliterate and join runs of ASCII letters and digits."""
    return _slug(
        _configured_unidecode(
            txt, errors=errors, replacement=replacement, normalize=normalize, emoji=emoji
        ),
        separator,
        lowercase,
        max_length,
    )


class Transliterator:
    """Reusable translator with a private, immutable longest-prefix dictionary."""

    __slots__ = ("_options",)

    def __init__(
        self,
        mapping=None,
        dictionary=None,
        *,
        errors="compat",
        replacement="?",
        normalize=None,
        emoji=False,
    ):
        from collections.abc import Mapping

        options = _options(errors, replacement, normalize, emoji)
        entries = {}
        for source, single in ((mapping, True), (dictionary, False)):
            if source is None:
                continue
            if not isinstance(source, Mapping):
                raise TypeError("mapping and dictionary must be mappings")
            for key, value in source.items():
                if not isinstance(key, str) or not isinstance(value, str):
                    raise TypeError("keys and values must be strings")
                if not key or (single and len(key) != 1):
                    raise ValueError(
                        "mapping keys must be single characters and dictionary keys nonempty"
                    )
                entries[_normalize(normalize, key) if normalize else key] = value
        compiled = _native._compile(entries.items()) if entries else None
        self._options = options._replace(dictionary=compiled)

    def __call__(self, txt):
        return _convert(txt, self._options)

    def lookup(self, char):
        return _lookup(char, self._options)

    def length(self, txt):
        return _convert(txt, self._options, _LENGTH)

    def bytes(self, txt):
        return _convert(txt, self._options, _BYTES)

    def into(self, txt, buffer):
        return _convert(txt, self._options, _INTO, buffer)

    def iter(self, texts):
        _check_texts(texts)
        return map(self, texts)

    def batch(self, texts, *, workers=1):
        return _batch(texts, self._options, workers)

    def with_offsets(self, txt):
        return _convert(txt, self._options, _OFFSETS)

    def slugify(self, txt, *, separator="-", lowercase=True, max_length=None):
        return _slug(self(txt), separator, lowercase, max_length)


# The native entry points keep the default vectorcall fast path.
_native._configured_unidecode = _configured_unidecode
_native._configured_unidecode_batch = _configured_batch


def main() -> None:
    import sys

    if len(sys.argv) > 1:
        print(unidecode(" ".join(sys.argv[1:])))
    else:
        for line in sys.stdin:
            sys.stdout.write(unidecode(line))
