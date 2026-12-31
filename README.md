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

## Emoji tools and localized names

```python
import text_unidecodez as z

assert z.emojize(":red_heart: :unknown:") == "❤️ :unknown:"
assert z.extract_emoji("A👩🏽‍💻B🇨🇳") == ["👩🏽‍💻", "🇨🇳"]
assert z.count_emoji("👨‍👩‍👧‍👦😀") == 2
assert z.is_emoji("👩🏽‍💻") and not z.is_emoji("😀😀")
assert z.remove_emoji("Hello😀!") == "Hello!"
assert z.strip_emoji_modifiers("👩🏽‍💻") == "👩‍💻"
assert z.emoji_name("😀", lang="zh") == "嘿嘿"
assert z.symbol_name("∞") == "infinity"
assert z.symbol_name("€", "zh") == "欧元符号"
```

Extraction preserves input spelling. When multiple spellings share a shortcode, `emojize` returns the fully qualified form. Shortcodes always use English. Localized names use CLDR annotations and fall back to English, then the shortcode or Unicode character name. `NAME_LANGUAGES` contains `en`, `zh`, `zh-Hant`, `ja`, `ko`, `fr`, `de`, `es`, `it`, `pt`, `ru`, `ar` and `hi`. Regional tags such as `zh-TW` select the corresponding supported locale.

## Selective conversions

Each operation accepts a string and returns a string. Use individual functions to keep unrelated compatibility characters intact.

| Function | Input | Result |
|---|---|---|
| `to_halfwidth` | `Ａ１　ガ` | `A1 ｶﾞ` |
| `to_fullwidth` | `A1 ｶﾞ` | `Ａ１　ガ` |
| `normalize_digits` | `١٢٣४５½` | `12345½` |
| `normalize_fractions` | `½ ⅞` | `1/2 7/8` |
| `normalize_superscripts` | `m²` | `m2` |
| `normalize_subscripts` | `H₂O` | `H2O` |
| `normalize_circled` | `①②③` | `123` |
| `normalize_roman` | `ⅣⅫ` | `IVXII` |
| `normalize_math` | `𝐇𝐞𝐥𝐥𝐨` | `Hello` |
| `normalize_units` | `㎏` | `kg` |
| `expand_ligatures` | `ﬁ ﬃ` | `fi ffi` |
| `strip_diacritics` | `café` | `cafe` |
| `casefold` | `Straße` | `strasse` |
| `normalize_currency` | `€10` | `EUR10` |

`strip_diacritics` removes marks with a nonzero canonical combining class after decomposition. This can change meaning in many languages. `currency_code` looks up one supported currency symbol. Both currency functions use fixed conventions for ambiguous symbols, including `$` for USD, `¥` for JPY and `￥` for CNY.

## Names, code points and escaping

```python
import text_unidecodez as z

assert z.unicode_name(0x41) == "LATIN CAPITAL LETTER A"
assert z.unicode_lookup("grinning face") == "😀"
assert z.to_codepoints("中😀") == ["U+4E2D", "U+1F600"]
assert z.from_codepoints(["U+4E2D", 0x1F600]) == "中😀"
assert z.unicode_unescape(r"中\U0001f600") == "中😀"
assert z.unicode_unescape(z.unicode_escape("café\n")) == "café\n"
assert z.html_escape("© & €") == "&copy; &amp; &euro;"
assert z.html_unescape("&copy; &#x1F600;") == "© 😀"
```

`unicode_name` accepts a single character or integer and returns `default` (initially `None`) for unnamed characters. `unicode_lookup` accepts canonical Unicode 18.0 character names case-insensitively. Unknown names, aliases and named sequences raise `KeyError`. Unicode escapes follow Python's `unicode_escape` codec. HTML escaping uses named entities when available and escapes quotes by default.

## Character properties, graphemes and display width

```python
import text_unidecodez as z

assert z.unicode_info("中")["category"] == "Lo"
assert z.unicode_script("中") == "Han"
assert z.unicode_block("中") == "CJK Unified Ideographs"
assert z.detect_scripts("Hello 世界!") == {"Latin", "Han"}
text = "A👩🏽‍💻中e\u0301"
assert z.graphemes(text) == ["A", "👩🏽‍💻", "中", "e\u0301"]
assert z.grapheme_len(text) == 4
assert z.grapheme_slice(text, 1, 3) == "👩🏽‍💻中"
assert z.display_width(text) == 6
assert z.display_width("·", ambiguous=2) == 2
```

`unicode_info` also reports the code point, Unicode name, script, block, East Asian width, UTF-8 byte count, UTF-16 code units and emoji recognition. `detect_scripts` excludes Common, Inherited and Unknown unless `include_common=True`. Single-character predicates include `is_han`, `is_latin`, `is_greek`, `is_cyrillic`, `is_arabic`, `is_hiragana`, `is_katakana` and `is_hangul`.

Grapheme boundaries follow [UAX #29](https://www.unicode.org/reports/tr29/). Slicing supports negative indexes and steps. `display_width` estimates terminal columns per cluster using [East Asian Width](https://www.unicode.org/reports/tr11/) and emoji presentation. Ambiguous characters take one column by default. Controls including tabs and newlines contribute zero. Actual rendering depends on the terminal and font.

## Language profiles

```python
import text_unidecodez as z

assert z.pinyin("北京") == "bei jing"
assert z.pinyin("重庆银行", tones=True) == "chóng qìng yín háng"
assert z.pinyin("重庆市", dictionary={"重庆市": "Chongqing"}) == "Chongqing"
assert z.kana_to_romaji("こんにちは") == "konnichiwa"
assert z.hangul_to_roman("한글") == "hangeul"
assert z.greek_letter_names("αβγ") == "alpha beta gamma"
assert z.romanize("Москва", language="ru") == "Moskva"
```

Select one profile explicitly with `romanize(text, language)`. The `ascii` profile applies the original transliteration table. Other profiles preserve unrelated scripts. Supply a `dictionary` to customize a character or phrase. The longest match wins and user entries override identical built-in keys. Values are inserted literally.

| Profile | Coverage |
|---|---|
| `zh` | First Unihan Mandarin reading for 44,355 characters and a small set of common phrase exceptions. Use `tones=True` for tone marks. The default retains ü. Use a dictionary for context-dependent readings. |
| `ja` | Hiragana, katakana and halfwidth kana, including common digraphs and doubled consonants. Long vowel marks repeat the vowel. Kanji need dictionary entries. |
| `ko` | Hangul syllables and common sound changes such as liaison and nasalization. Lexical exceptions need dictionary entries. |
| `el` | English names of Greek letters, useful for formulas. |
| `ru` | Letter-based Russian romanization. |

The default separator between consecutive matches is a space for `zh` and `el`, and empty for other profiles. The `ko` and `ascii` profiles do not accept nonempty separators.

## Text cleaning and reusable pipelines

```python
from text_unidecodez import TextProcessor, clean_text

assert clean_text("\ufeffHello\x00\tworld") == "Hello\tworld"
processor = TextProcessor(
    normalize="NFKC", width="half", digits="ascii", diacritics="strip",
    emoji="shortcode", whitespace="normalize", punctuation="ascii", remove_controls=True,
)
assert processor("Ｈｅｌｌｏ　café 😀") == "Hello cafe :grinning_face:"
pinyin = TextProcessor(language="zh", tones=True, emoji="remove")
assert pinyin.batch(["北京😀", "重庆"], workers=2) == ["běi jīng", "chóng qìng"]
assert list(pinyin.iter(["北京"])) == ["běi jīng"]
assert list(pinyin.batches(["北京", "重庆"], 1)) == [["běi jīng"], ["chóng qìng"]]
```

`TextProcessor()` preserves its input by default. It validates settings once and copies the dictionary. Enabled steps run in this order.

1. Remove the BOM, controls and zero-width characters as requested by `remove_bom`, `remove_controls` and `remove_zero_width`.
2. Handle emoji with `"preserve"`, `"shortcode"` or `"remove"`.
3. Apply Unicode normalization, width (`"half"` or `"full"`), decimal digits (`"ascii"`), diacritics (`"strip"`), `casefold=True` and punctuation (`"ascii"`).
4. Collapse whitespace with `"normalize"` or keep line breaks with `"lines"`.
5. Apply the optional `language` profile with its `tones`, `separator` and `dictionary` settings.

`clean_text` accepts steps 1–4 and enables BOM and control removal by default. Standalone helpers include `remove_bom`, `remove_controls`, `remove_zero_width`, `remove_categories`, `normalize_quotes`, `normalize_dashes`, `normalize_punctuation`, `normalize_newlines` and `normalize_whitespace`. Controls preserve common whitespace unless `keep_whitespace=False`. Zero-width removal keeps joiners unless `joiners=True`. For example, `remove_categories(text, ["P", "Sc"])` removes punctuation and currency symbols.

Batch methods preserve order. With multiple workers, language profiles use native workers after cleanup. Cleanup-only batches use a Python thread pool. Use `batches` to bound memory when processing a large iterable.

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
- `src/tables.zig` embeds five immutable indexes from `src/unicode/` with `@embedFile`. Character names, localized labels, property strings and shortcodes use indexed UTF-8 pools. Selective conversions use a paged lookup table. The extension reads these indexes directly without opening data files or building Python dictionaries at runtime.
- `src/unicode.zig` implements property lookup, grapheme boundaries and width. `src/romanize.zig` reads a two-level Mandarin index and handles Hangul syllables. Run `uv run scripts/generate_unicode.py` to regenerate the Unicode tables and grapheme conformance fixture. The emoji generator produces both the forward trie and reverse shortcode table. Rebuild the extension after regeneration. Pass `--cache DIR` to reuse verified downloads or `--check` to verify selective conversions, Unicode names, Mandarin readings and localized labels against the installed package. The generator pins [Unicode 18.0](https://www.unicode.org/Public/18.0.0/ucd/) including [Unihan](https://www.unicode.org/reports/tr38/) and [CLDR 49.1](https://unicode.org/Public/cldr/49.1/). See the [CLDR license](src/unicode/CLDR-LICENSE.txt). Resources ship with the wheel and require no network access.
- `src/text-unidecode/table.bin` is a reformatted version of Mikhail Korobov's [text-unidecode 1.3](https://pypi.org/project/text-unidecode/1.3/) data. It stores deduplicated ASCII strings, 16-bit offsets, and four-bit lengths. The mapping values are unchanged. Run `uv run scripts/generate_table.py` to regenerate it from the verified upstream file. See the [upstream license](src/text-unidecode/LICENSE.txt).
