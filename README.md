# text-unidecodez

`text-unidecodez` is a Unicode-to-ASCII transliteration library written in Zig and available as a CPython extension. The Python function `unidecode(txt)` takes a `str` and returns a `str`.

```python
from text_unidecodez import unidecode, unidecode_batch

assert unidecode("北京") == "Bei Jing "
assert unidecode(txt="Москва") == "Moskva"
assert unidecode("café😀") == "cafe"
assert unidecode_batch(["北京", "café", "😀"]) == ["Bei Jing ", "cafe", ""]
```

The function processes one code point at a time and preserves trailing spaces and placeholders in the mapping table. It keeps U+0000 unchanged and skips code points above U+FFFF. This behavior matches `text-unidecode` 1.3.

## Batch conversion

`unidecode_batch(texts: Iterable[str]) -> list[str]` preserves input order and produces one result per string, including empty results. It preallocates the result list for built-in lists and tuples. It consumes generators one item at a time and stops at the first error. A bare string or a non-string item raises `TypeError`.

```python
from text_unidecodez import unidecode_batch

names = (name.strip() for name in ["  Москва", "München  "])
assert unidecode_batch(texts=names) == ["Moskva", "Munchen"]
```

## Build and test

Building from source requires Zig 0.17.1, CPython 3.13 or later, and the matching Python development headers. Run these commands from the repository root with `uv` installed.

```sh
uv sync --locked
uv run text-unidecodez "你好，世界！"
zig build test
uv build
```

By default, `zig build` uses `.venv/bin/python` to build the extension in place. Pass `-Dpython=/path/to/python` to select another interpreter. To run only the Zig core tests, use `zig test src/root.zig`.

The test suite uses `text-unidecode` as a development dependency to compare results across all Unicode code points. The installed wheel has no runtime dependency on it.

## Performance

The Zig core computes the output size before allocating the result. The Python extension reuses plain ASCII strings and CPython's cached single-character ASCII results. When the interpreter does not expose an ASCII flag, the extension scans the ASCII prefix with SIMD on supported targets and handles the remaining code units individually.

Run `uv run benchmarks/benchmark.py` to measure median call time and peak Python allocations on your machine. The benchmark compares batch conversion with a list comprehension on the same inputs.

## Implementation

- `src/root.zig` owns the mapping table, output sizing, transliteration, and batch processing. Its standalone Zig API exposes `replacement(codepoint)` and `unidecode(allocator, text)`. The latter accepts UTF-8 input and returns a slice the caller must free. `PythonApi` defines the two Python entry points using bindings supplied at compile time.
- `src/python.zig` provides reusable CPython bindings for module registration, arguments, strings, iterators, lists, exceptions, and reference counting.
- `src/main.zig` connects the bindings to `PythonApi` and registers `unidecode` and `unidecode_batch` in `text_unidecodez._native`. The Python package lives in `python/text_unidecodez/`.

On CPython 3.13, the bindings implement the Unicode macros in Zig for little-endian platforms with a 4-byte Unicode state field. The build reads field offsets and struct sizes from `Python.h`. Other 3.13 layouts use a UCS-4 copy. On CPython 3.14 and later, the extension accesses string buffers directly through functions exported by the interpreter.

## Data source

The extension embeds `src/text-unidecode/data.bin` at compile time. The file comes unmodified from Mikhail Korobov’s [text-unidecode 1.3](https://pypi.org/project/text-unidecode/1.3/). See the [upstream license](src/text-unidecode/LICENSE.txt).
