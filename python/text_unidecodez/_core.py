"""Shared conversion settings, native callbacks and reusable ASCII transliteration."""

import sys
from collections.abc import Iterable, Iterator, Mapping
from typing import Literal, NamedTuple
from unicodedata import combining
from unicodedata import normalize as _normalize

from . import _native
from ._native import unidecode, unidecode_batch

if sys.version_info >= (3, 12):
    from collections.abc import Buffer
    from itertools import batched
else:
    import operator
    from itertools import islice

    # The native buffer protocol checks writability and contiguity.
    Buffer = object

    def batched(iterable, n):
        """Match itertools.batched, including immediate argument validation."""
        n = operator.index(n)
        if n < 1:
            raise ValueError("batch size must be positive")
        if n > sys.maxsize:
            raise OverflowError("batch size is too large")
        source = iter(iterable)
        return iter(lambda: tuple(islice(source, n)), ())


_Errors = Literal["compat", "ignore", "replace", "preserve", "strict"]
_Form = Literal["NFC", "NFD", "NFKC", "NFKD"] | None


class _Options(NamedTuple):
    policy: int
    replacement: str
    form: _Form
    dictionary: object | None
    emoji: bool

    @property
    def use_native_defaults(self) -> bool:
        return self.policy == 0 and self.dictionary is None and not self.form and not self.emoji


_POLICIES = ("compat", "ignore", "replace", "preserve", "strict")
_TEXT, _LENGTH, _BYTES, _INTO, _OFFSETS, _EMOJI_LOOKUP = range(6)


class UnidecodeError(UnicodeEncodeError):
    """A character has no mapping under the strict policy."""

    @property
    def index(self) -> int:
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


def _check_texts(texts):
    if isinstance(texts, (str, bytes, bytearray)):
        raise TypeError("expected an iterable of strings")


def _check_workers(workers):
    if type(workers) is not int or not 1 <= workers <= 32:
        raise ValueError("workers must be an integer from 1 to 32")


def _batch(texts, options, workers):
    _check_texts(texts)
    _check_workers(workers)
    if workers == 1:
        if options.use_native_defaults:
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


def _slug(text, separator, lowercase, max_length):
    if not isinstance(separator, str) or not separator.isascii():
        raise ValueError("separator must be an ASCII string")
    if type(lowercase) is not bool:
        raise TypeError("lowercase must be bool")
    if max_length is None:
        max_length = sys.maxsize
    if type(max_length) is not int or max_length < 0:
        raise ValueError("max_length must be a non-negative integer or None")
    return _native._slugify(text, separator, lowercase, max_length)


def slugify(
    txt: str,
    *,
    separator: str = "-",
    lowercase: bool = True,
    max_length: int | None = None,
    normalize: _Form = "NFKC",
    errors: _Errors = "ignore",
    replacement: str = "?",
    emoji: bool = False,
) -> str:
    """Transliterate and join runs of ASCII letters and digits."""
    return _slug(
        _configured_unidecode(
            txt, errors=errors, replacement=replacement, normalize=normalize, emoji=emoji
        ),
        separator,
        lowercase,
        max_length,
    )


def _compile_dictionary(dictionary, *, prepare=None, entries=None):
    """Copy single characters and phrases into one native longest-match trie."""
    if entries is None:
        entries = {}
    if dictionary is not None:
        if not isinstance(dictionary, Mapping):
            raise TypeError("dictionary must be a mapping")
        for key, value in dictionary.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise TypeError("dictionary keys and values must be strings")
            if not key:
                raise ValueError("dictionary keys must be nonempty")
            entries[prepare(key) if prepare else key] = value
    return _native._compile(entries.items()) if entries else None


class _Processor:
    """Ordered streaming methods shared by both public processors."""

    __slots__ = ()

    def __call__(self, txt: str) -> str:
        raise NotImplementedError

    def batch(self, texts: Iterable[str], *, workers: int = 1) -> list[str]:
        raise NotImplementedError

    def iter(self, texts: Iterable[str]) -> Iterator[str]:
        """Convert lazily, consuming one input per result."""
        _check_texts(texts)
        return map(self._iter_target(), texts)

    def _iter_target(self):
        return self

    def batches(
        self, texts: Iterable[str], batch_size: int = 4096, *, workers: int = 1
    ) -> Iterator[list[str]]:
        """Yield lists with at most batch_size results, preserving input order."""
        _check_texts(texts)
        _check_workers(workers)
        return (self.batch(chunk, workers=workers) for chunk in batched(texts, batch_size))


class Transliterator(_Processor):
    """Reusable ASCII transliterator with a private longest-prefix dictionary."""

    __slots__ = ("_options",)

    def __init__(
        self,
        dictionary: Mapping[str, str] | None = None,
        *,
        errors: _Errors = "compat",
        replacement: str = "?",
        normalize: _Form = None,
        emoji: bool = False,
    ) -> None:
        options = _options(errors, replacement, normalize, emoji)
        compiled = _compile_dictionary(
            dictionary, prepare=(lambda key: _normalize(normalize, key)) if normalize else None
        )
        self._options = options._replace(dictionary=compiled)

    def __call__(self, txt: str) -> str:
        return _convert(txt, self._options)

    def _iter_target(self):
        # Decide once per iterator. Subclasses can override __call__.
        if type(self) is Transliterator and self._options.use_native_defaults:
            return unidecode
        return self

    def lookup(self, char: str | int) -> str:
        """Look up one character or code point, or one emoji sequence with emoji=True."""
        return _lookup(char, self._options)

    def length(self, txt: str) -> int:
        """Count output code points without materializing the result."""
        return _convert(txt, self._options, _LENGTH)

    def bytes(self, txt: str) -> bytes:
        """Encode output as UTF-8 using surrogatepass."""
        return _convert(txt, self._options, _BYTES)

    def into(self, txt: str, buffer: Buffer) -> int:
        """Write UTF-8 into a contiguous writable buffer and return the byte count."""
        return _convert(txt, self._options, _INTO, buffer)

    def batch(self, texts: Iterable[str], *, workers: int = 1) -> list[str]:
        return _batch(texts, self._options, workers)

    def with_offsets(self, txt: str) -> tuple[str, list[tuple[int, int]]]:
        """Return the result and a half-open output span per input code point."""
        return _convert(txt, self._options, _OFFSETS)

    def slugify(
        self,
        txt: str,
        *,
        separator: str = "-",
        lowercase: bool = True,
        max_length: int | None = None,
    ) -> str:
        return _slug(self(txt), separator, lowercase, max_length)


# The native entry points keep the default vectorcall fast path.
_native._configured_unidecode = _configured_unidecode
_native._configured_unidecode_batch = _configured_batch
