from collections.abc import Buffer, Iterable, Iterator, Mapping
from typing import Literal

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
