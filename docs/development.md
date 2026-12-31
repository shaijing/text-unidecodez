# Development

[Documentation](README.md) · [Project overview](../README.md)

## Set up the checkout

Use `uv` to manage Python, the project environment and the locked development dependencies. Source builds require Zig 0.17.1 and CPython 3.10+ with matching development headers. Run the following commands from the repository root.

```sh
uv sync --locked
uv run text-unidecodez "你好，世界！"
```

The checkout defaults to Python 3.13 via `.python-version`. `uv sync` installs the project in `.venv`, including the Zig extension. Use `uv run python` for an interactive session. You can run all the commands below without activating the environment.

## Add the library to another project

From the consuming project's root, use `uv add` with the path to this checkout. Replace the example path with your local directory.

```sh
uv add /path/to/text-unidecodez
uv run python -c "from text_unidecodez import unidecode; print(unidecode('café'))"
```

You can also pass the path to a compatible wheel to `uv add` to skip local compilation.

## Run checks and tests

```sh
uv run ruff check .
uv run zig build test
```

The combined suite runs the Zig and Python tests, including a comparison of all Unicode code points against the pinned reference package. Debug test artifacts are isolated from the editable install. Use `uv run zig test src/root.zig` for the Zig tests alone.

To test the minimum supported Python version in an isolated environment while keeping the checkout on Python 3.13, run the Python suite with an explicit interpreter.

```sh
uv run --isolated --locked --python 3.10 python -m unittest discover -s tests
```

## Benchmark

Build the optimized extension in place before timing it. The [benchmark report](../benchmarks/RESULTS.md) covers latency, peak traced allocations and worker scaling.

```sh
uv run zig build -Doptimize=ReleaseFast -Dcpu=baseline
uv run benchmarks/benchmark.py
uv run benchmarks/compare.py
```

## Build distributions

Use `uv build` to create a source distribution and a native wheel in `dist/`. To build only a wheel for a specific CPython version, use `uv build --wheel --python 3.10`.

For a direct in-place build, use `uv run zig build`. The Zig build defaults to the checkout's `.venv`. Pass `-Dpython=/path/to/python` to select another interpreter.

## Cross-platform wheels

To build standard CPython 3.13 wheels on Linux x86-64 for Linux x86-64 and ARM64, macOS 12+ Intel and Apple Silicon, and Windows x64, run `uv run --python 3.13 scripts/build_wheels.py`. This downloads matching target headers with `uv`, compiles each binary with Zig, and runs `wheel pack` through `uvx`. Use `--headers PATH` to reuse target installations.

## Implementation and data

- `src/root.zig` owns transliteration, offsets, the dictionary, slugs, and parallel work. The standalone Zig functions are `replacement(codepoint)` and `unidecode(allocator, text)`. The latter accepts UTF-8 and returns a caller-owned slice.
- `src/python.zig` supplies generic CPython bindings. On little-endian CPython 3.10–3.13 with a four-byte Unicode state, it reads offsets and structure sizes from the target headers. Other layouts on those versions use a UCS-4 copy. CPython 3.14+ uses exported Unicode accessors.
- `src/main.zig` registers the native functions. The package in `python/text_unidecodez` supplies the public API, lazy iteration, and normalization through Python's `unicodedata`.

## Embedded Unicode data

The wheel includes the data needed for offline use. The generators pin [Unicode 18.0](https://www.unicode.org/Public/18.0.0/ucd/), including [Unihan](https://www.unicode.org/reports/tr38/), and [CLDR 49.1](https://unicode.org/Public/cldr/49.1/). See the [Unicode license](../src/unicode/LICENSE.txt) and [CLDR license](../src/unicode/CLDR-LICENSE.txt).

| Source | Responsibility |
|---|---|
| `src/emoji.zig` | Matches sequences in the `src/unicode/emoji.bin` trie. |
| `src/tables.zig` | Embeds five immutable indexes from `src/unicode/` with `@embedFile`. Names, localized labels, property strings and shortcodes use indexed UTF-8 pools. Selective conversions use a paged lookup table. |
| `src/unicode.zig` | Looks up character properties and computes grapheme boundaries and display width. |
| `src/romanize.zig` | Reads the two-level Mandarin index and handles Hangul syllables. |

### Regenerate and verify the tables

Run the generators from the repository root. The first generates the forward emoji trie and reverse shortcode table. The second generates the other Unicode tables and the grapheme conformance fixture. Rebuild the extension before verifying the new data.

```sh
uv run scripts/generate_emoji.py
uv run scripts/generate_unicode.py
uv run zig build
uv run scripts/generate_emoji.py --check
uv run scripts/generate_unicode.py --check
```

For offline verification, pass a local `emoji-test.txt` path to the emoji generator and `--cache DIR` to the Unicode generator with previously downloaded files. The checks cover emoji sequences, selective conversions, character names, Mandarin readings and localized labels.

## Transliteration table

`src/text-unidecode/table.bin` is a reformatted version of Mikhail Korobov's [text-unidecode 1.3](https://pypi.org/project/text-unidecode/1.3/) data. It stores deduplicated ASCII strings, 16-bit offsets, and four-bit lengths. The mapping values are unchanged. Run `uv run scripts/generate_table.py` to regenerate it from the verified upstream file. See the [upstream license](../src/text-unidecode/LICENSE.txt).
