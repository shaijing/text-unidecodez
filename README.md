# text-unidecodez

`text-unidecodez` is a Unicode-to-ASCII transliteration library written in Zig and available as a CPython extension. The Python function `unidecode(txt)` takes a `str` and returns a `str`.

```python
from text_unidecodez import unidecode

assert unidecode("北京") == "Bei Jing "
assert unidecode(txt="Москва") == "Moskva"
assert unidecode("café😀") == "cafe"
```

The function processes one code point at a time and preserves trailing spaces and placeholders in the mapping table. It keeps U+0000 unchanged and skips code points above U+FFFF. This behavior matches `text-unidecode` 1.3.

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

## Implementation

- `src/root.zig` builds the mapping index at compile time and exposes `replacement(codepoint)` and `unidecode(allocator, text)`. The latter accepts UTF-8 input. The caller must free the returned slice.
- `src/python.zig` handles CPython module registration, argument parsing, and string access. On CPython 3.13, it implements the Unicode macros in Zig for little-endian platforms with a 4-byte Unicode state field. The build reads field offsets and struct sizes from `Python.h`. Other 3.13 layouts use a UCS-4 copy. On CPython 3.14 and later, the extension accesses string buffers directly through functions exported by the interpreter.
- `src/main.zig` registers `text_unidecodez._native.unidecode`. The Python package lives in `python/text_unidecodez/`.

## Data source

The extension embeds `src/text-unidecode/data.bin` at compile time. The file comes unmodified from Mikhail Korobov’s [text-unidecode 1.3](https://pypi.org/project/text-unidecode/1.3/). See the [upstream license](src/text-unidecode/LICENSE.txt).
