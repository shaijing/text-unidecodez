# Development

[Documentation](README.md) · [Project overview](../README.md)

## Set up the checkout

Use `uv` to manage Python, the project environment and the locked development dependencies. Source builds require Git, Zig 0.17.1 and CPython 3.10+ with matching development headers. Run the following commands from the repository root.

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

[ZigForge](https://github.com/shaijing/zigforge) reads `[tool.zigforge]` in `pyproject.toml`. The Python backend and the Zig helper in `build.zig.zon` pin the same Git commit. The first source build needs GitHub access for both downloads. Zig verifies the helper's package hash and caches it. Installing a prebuilt wheel does not require Git, Zig or ZigForge.

`build.zig` uses `zigforge.addExtension` for CPython headers, the extension suffix and platform linking. It supplies the Unicode layout for CPython 3.10–3.13 through `extra_header` and imports the Zig core separately. When updating the backend, update the helper with `zig fetch --save=zigforge https://github.com/shaijing/zigforge/archive/COMMIT.tar.gz` using the same full commit ID.

```sh
uv build
uv build --wheel --python 3.10
uv build --wheel -Coptimize=ReleaseSmall
```

The first command builds a source archive and a native wheel in `dist/`. The others build only the requested wheel. The defaults are `ReleaseFast` and `baseline`. Use `uv sync --locked` for editable development. It places the extension beside the Python sources, so you can edit Python files without reinstalling.

For a direct in-place build, use `uv run zig build`. This also installs the extension in `zig-out/`. Use `uv run zig build extension` to install only to the build prefix. The Zig build defaults to the checkout's `.venv`. Pass `-Dpython=/path/to/python` to select another interpreter.

The backend looks for `zig` on `PATH`. Set `ZIG` to the compiler executable's absolute path to override it. You can build just the source archive with `uv build --sdist` without installing Zig.

## GitHub Actions

The **Build Python wheels** workflow in `.github/workflows/build.yml` runs only when you push a tag matching `v*` or start it manually. Each run builds wheels for CPython 3.10 through 3.15 on Linux, macOS and Windows. It installs Zig 0.17.1 and uses [uv on GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/) to select the Python interpreter for each job.

Each job tests the Zig code, builds a wheel from the source archive and tests the installed wheel in an isolated environment. To reproduce the Python 3.10 job locally in a clean checkout, run the following commands in Bash.

```sh
uv python install 3.10
zig test src/root.zig
uv build --python 3.10 --out-dir dist/ci-310
uv run --no-project --isolated --python 3.10 --with dist/ci-310/*.whl --with text-unidecode==1.3 python -I -m unittest discover -s tests
```

To run the full matrix without publishing a release, choose **Actions → Build Python wheels → Run workflow**. Download the tested wheels and source archive from the run's **Artifacts** section.

Native builds target glibc 2.28 on Linux x86-64 and ARM64, macOS 12 on Intel and Apple Silicon, and MinGW on Windows x64. The macOS wheel contains the architecture of the running interpreter.

### GitHub Releases

Pushing a tag matching `v*` starts the build and publishes a [GitHub Release](https://github.com/shaijing/text-unidecodez/releases) after every job in the matrix passes. GitHub generates the release notes. The release includes one wheel per matrix job and one source archive, currently 18 wheels and one `.tar.gz` file.

The release job checks the artifact count and verifies that the tag still points to the tested commit. Rerunning a tag build for an existing release replaces matching assets and preserves the release notes. Only the release job has `contents: write` permission. The workflow uses GitHub's built-in token and does not publish to PyPI.

## Cross-platform wheels

Choose a target with `-Ctarget` and select the CPython ABI with `--python`. The following commands build individual wheels from a Linux x86-64 checkout.

```sh
uv build --wheel --python 3.13 -Ctarget=x86_64-linux-gnu.2.28
uv build --wheel --python 3.13 -Ctarget=aarch64-linux-gnu.2.28
uv build --wheel --python 3.13 -Ctarget=aarch64-macos.12.0
uv build --wheel --python 3.13 -Ctarget=x86_64-macos.12.0
uv build --wheel --python 3.13 -Ctarget=x86_64-windows-gnu
```

For a different OS or architecture, the backend downloads the matching CPython headers through `uv` and uses the target's import library on Windows. The cache defaults to `~/.cache/zigforge`. Pass `-Cheaders=/path/to/cache` to reuse an existing cache. Cross builds require a standard CPython interpreter with a matching target distribution available through `uv`. Free-threaded and editable builds are native only.

To build all five targets, use `uv run --python 3.13 scripts/build_wheels.py`. The script calls the same backend for each wheel. Use `--headers PATH` to select a shared cache and `--out PATH` to change the output directory.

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
