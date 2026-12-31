from collections.abc import Callable, Iterable
from typing import Any

from ._core import _Errors, _Form

_configured_unidecode: Callable[..., str]
_configured_unidecode_batch: Callable[..., list[str]]

def unidecode(
    txt: str,
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    emoji: bool = ...,
) -> str: ...
def unidecode_batch(
    texts: Iterable[str],
    *,
    errors: _Errors = ...,
    replacement: str = ...,
    normalize: _Form = ...,
    workers: int = ...,
    emoji: bool = ...,
) -> list[str]: ...
def _compile(items: Iterable[tuple[str, str]], /) -> object: ...
def _scan(txt: str, mode: int, /) -> Any: ...
def _convert(
    txt: str,
    policy: int,
    replacement: str,
    mode: int,
    buffer: object,
    dictionary: object,
    emoji: int,
    /,
) -> Any: ...
def _parallel(
    texts: tuple[str, ...],
    policy: int,
    replacement: str,
    dictionary: object,
    workers: int,
    emoji: int,
    /,
) -> list[str]: ...
def _slugify(txt: str, separator: str, lowercase: bool, limit: int, /) -> str: ...
def _field(cp: int, column: int, /) -> str: ...
def _name(cp: int, /) -> str | None: ...
def _lookup(name: str, /) -> str | None: ...
def _label(glyph: str, locale: int, /) -> str | None: ...
def _translate(txt: str, kind: str, /) -> str: ...
