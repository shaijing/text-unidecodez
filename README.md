# text-unidecodez

Unicode transliteration in Zig for CPython 3.13 and later. The default `unidecode(txt)` matches `text-unidecode` 1.3, including trailing spaces, placeholders, embedded NULs, and skipped supplementary characters. The extension has no third-party runtime dependencies.

```python
from text_unidecodez import unidecode, unidecode_batch, lookup

assert unidecode("你好，世界！") == "Ni Hao ,Shi Jie !"
assert unidecode(txt="Москва") == "Moskva"
assert unidecode_batch(["北京", "café", "😀"]) == ["Bei Jing ", "cafe", ""]
assert lookup(0x5317) == lookup("北") == "Bei "
```

## Emoji shortcodes

Use `demojize` to replace emoji while preserving the rest of the text. Pass `emoji=True` to transliterate the surrounding text as well. Both use a built-in index and work offline without a user-supplied mapping.

```python
from text_unidecodez import demojize, lookup, unidecode, unidecode_batch

assert demojize("北京😀") == "北京:grinning_face:"
assert unidecode("北京😀", emoji=True) == "Bei Jing :grinning_face:"
assert lookup("👩🏽‍💻", emoji=True) == ":woman_technologist_medium_skin_tone:"
assert unidecode_batch(["🇨🇳", "❤️"], emoji=True) == [":flag_china:", ":red_heart:"]
assert unidecode("北京😀") == "Bei Jing "
```

The shortcodes are generated from English names in the [Unicode Emoji 18.0 data](https://www.unicode.org/Public/18.0.0/emoji/emoji-test.txt). The library lowercases the names, simplifies accents, and joins words with underscores. Shortcodes can differ from aliases used by chat apps. Both qualified and unqualified forms are recognized, including bare symbols such as ©. An explicit text presentation selector (U+FE0E) suppresses emoji matching.

The `emoji` option also works with `Transliterator`, streams, buffers, offsets, and slugs. Normalization runs first. The longest matching sequence wins, with custom mappings taking priority on ties. Every code point in a recognized sequence shares its output span. Unrecognized code points follow the selected error policy during transliteration.

## Choosing a conversion policy

Pass `errors`, `replacement`, and `normalize` as keyword arguments. An unmapped character is a code point above U+FFFF or an entry containing exactly `[?]` with or without a trailing space. An empty mapping still produces an empty string under every policy. U+0000 is preserved.

| `errors` | Action for an unmapped character | Result for `"café😀"` |
|---|---|---|
| `"compat"` (default) | Use the original table and skip code points above U+FFFF | `"cafe"` |
| `"ignore"` | Drop the character | `"cafe"` |
| `"replace"` | Insert `replacement`, which defaults to `"?"` | `"cafe?"` |
| `"preserve"` | Keep the original character | `"cafe😀"` |
| `"strict"` | Raise `UnidecodeError`, a subclass of `UnicodeEncodeError` | `.index == 4` |

Normalization is disabled by default. Set `normalize` to `"NFC"`, `"NFD"`, `"NFKC"`, or `"NFKD"` to normalize before looking up characters and phrases. Strict errors report the index in that normalized input. The Unicode version follows the running Python interpreter.

## Custom mappings and phrases

`Transliterator` copies its configuration into a private Zig trie at construction. It chooses the longest matching phrase, then a character override, then the built-in mapping. If the same normalized key appears in both arguments, the dictionary wins. Keys must be nonempty strings. Each `mapping` key must be a single code point before normalization. Values may be arbitrary strings, including empty strings, and are emitted once without recursive conversion.

```python
from text_unidecodez import Transliterator

convert = Transliterator(
    mapping={"€": "EUR", "😀": ":smile:"},
    dictionary={"重庆": "Chong Qing ", "重庆市": "Chongqing City"},
    errors="replace",
    normalize="NFC",
)
assert convert("重庆市") == "Chongqing City"
assert convert.batch(["€100", "😀"]) == ["EUR100", ":smile:"]
assert convert.slugify("重庆市") == "chongqing-city"
```

Instances also expose `lookup`, `length`, `bytes`, `into`, `iter`, and `with_offsets`. One instance can serve multiple threads.

## Output buffers and offsets

```python
from text_unidecodez import unidecode_len, unidecode_bytes, unidecode_into, unidecode_with_offsets

assert unidecode_len("北京") == 9
buffer = bytearray(32)
written = unidecode_into("北京", buffer)
assert buffer[:written] == unidecode_bytes("北京") == b"Bei Jing "

assert unidecode_with_offsets("A北京😀") == (
    "ABei Jing ", [(0, 1), (1, 5), (5, 10), (10, 10)]
)
assert unidecode_with_offsets("e\u0301", normalize="NFC") == ("e", [(0, 1), (0, 1)])
```

- `unidecode_len` counts output code points without materializing the result. Unicode replacement strings and preserved characters can require more bytes than this count.
- `unidecode_bytes` and `unidecode_into` use UTF-8 with `surrogatepass` for isolated surrogates. `into` returns the byte count and requires a writable C-contiguous buffer. A short buffer raises `BufferError` before any writes. Avoid concurrent access to the same destination.
- `unidecode_with_offsets` gives one half-open output range per original input code point. All characters consumed by a phrase share its range. Deleted characters get an empty range. A character expanded by normalization receives the smallest range covering its output.

## Batches and streams

```python
from text_unidecodez import unidecode_batch, unidecode_batches, unidecode_iter

texts = ["café", "北京", "😀"]
assert list(unidecode_iter(texts)) == ["cafe", "Bei Jing ", ""]
assert list(unidecode_batches(texts, batch_size=2)) == [["cafe", "Bei Jing "], [""]]
assert unidecode_batch(texts, workers=2) == unidecode_batch(texts)
```

All three APIs preserve order and take an iterable of strings. Pass a single string to `unidecode`. `unidecode_iter` consumes one item at a time. `unidecode_batches` bounds the number of results per list and defaults to 4,096.

Batch conversion defaults to one worker. Use `workers=2` through `32` for large inputs. The parallel path reads at most 4,096 inputs per internal chunk and can read ahead before reporting an error. Zig workers compute output lengths, then fill private buffers while detached from Python. The calling thread allocates and publishes Python objects. For short strings, thread creation can cost more than the conversion itself. Long single strings also release the GIL during native sizing and conversion.

## Slugs

```python
from text_unidecodez import slugify

assert slugify("  Café 北京!  ") == "cafe-bei-jing"
assert slugify("A & B", separator="_", lowercase=False) == "A_B"
```

`slugify` defaults to NFKC normalization and `errors="ignore"`. It joins runs of ASCII letters and digits with an ASCII separator, lowercases by default, and accepts an optional non-negative `max_length`. It never leaves a partial or trailing separator. The instance method uses the translator's own conversion settings.

## Build, test, and benchmark

Source builds require Zig 0.17.1, CPython 3.13+ with matching development headers, and a Python build frontend. With `uv` installed, run these commands from the repository root.

```sh
uv sync --locked
uv run text-unidecodez "你好，世界！"
zig build test
uv run benchmarks/benchmark.py
uv run benchmarks/compare.py
uv build
```

`zig build` builds the extension in place. Select an interpreter with `-Dpython=/path/to/python`. Run `zig test src/root.zig` for standalone Zig tests. The Python suite compares all Unicode code points against the pinned development dependency. Debug test artifacts are isolated from the editable install.

The [benchmark report](benchmarks/RESULTS.md) covers latency, peak traced allocations, and worker scaling. Rebuild with `zig build -Doptimize=ReleaseFast -Dcpu=baseline` before measuring a checkout that previously ran a debug build.

To build standard CPython 3.13 wheels on Linux x86-64 for Linux x86-64 and ARM64, macOS 12+ Intel and Apple Silicon, and Windows x64, run `uv run --python 3.13 scripts/build_wheels.py`. This downloads matching target headers with `uv`, compiles each binary with Zig, and runs `wheel pack` through `uvx`. Use `--headers PATH` to reuse target installations. For other native Python ABIs, use `uv build --wheel --python 3.14` or select the desired interpreter.

## Implementation and data

- `src/root.zig` owns transliteration, offsets, the dictionary, slugs, and parallel work. The standalone Zig functions are `replacement(codepoint)` and `unidecode(allocator, text)`. The latter accepts UTF-8 and returns a caller-owned slice.
- `src/python.zig` supplies generic CPython bindings. On little-endian CPython 3.13 with a four-byte Unicode state, it reads offsets and structure sizes from the target headers. Other 3.13 layouts use a UCS-4 copy. CPython 3.14+ uses exported Unicode accessors.
- `src/main.zig` registers the native functions. The package in `python/text_unidecodez` supplies the public API, lazy iteration, and normalization through Python's `unicodedata`.
- `src/emoji.zig` matches sequences in `src/unicode/emoji.bin`. Run `uv run scripts/generate_emoji.py --check` to verify the index and extension against the pinned Unicode data. Pass a local `emoji-test.txt` path for offline verification or omit `--check` to regenerate the index. See the [Unicode license](src/unicode/LICENSE.txt).
- `src/text-unidecode/table.bin` is a reformatted version of Mikhail Korobov's [text-unidecode 1.3](https://pypi.org/project/text-unidecode/1.3/) data. It stores deduplicated ASCII strings, 16-bit offsets, and four-bit lengths. The mapping values are unchanged. Run `uv run scripts/generate_table.py` to regenerate it from the verified upstream file. See the [upstream license](src/text-unidecode/LICENSE.txt).
