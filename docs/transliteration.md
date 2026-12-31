# ASCII transliteration

[Documentation](README.md) · [Project overview](../README.md)

Unicode transliteration in Zig for CPython 3.10 and later. The default `unidecode(txt)` matches `text-unidecode` 1.3, including trailing spaces, placeholders, embedded NULs, and skipped supplementary characters. The extension has no third-party runtime dependencies.

```python
from text_unidecodez import Transliterator, unidecode, unidecode_batch

assert unidecode("你好，世界！") == "Ni Hao ,Shi Jie !"
assert unidecode(txt="Москва") == "Moskva"
assert unidecode_batch(["北京", "café", "😀"]) == ["Bei Jing ", "cafe", ""]
convert = Transliterator()
assert convert.lookup(0x5317) == convert.lookup("北") == "Bei "
```

Use [language profiles](languages.md) for readings such as `běi jīng`. To keep emoji in ASCII output, enable [emoji shortcodes](emoji.md) with `emoji=True`.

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

`Transliterator` copies its configuration into a private Zig trie at construction. It chooses the longest matching phrase, then a character override, then the built-in mapping. Use one `dictionary` for characters and phrases. Keys must be nonempty strings. When keys normalize to the same string, the last entry wins. Values may be arbitrary strings, including empty strings, and are emitted once without recursive conversion.

```python
from text_unidecodez import Transliterator

convert = Transliterator(
    dictionary={"€": "EUR", "😀": ":smile:", "重庆": "Chong Qing ", "重庆市": "Chongqing City"},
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
from text_unidecodez import Transliterator

convert = Transliterator()

assert convert.length("北京") == 9
buffer = bytearray(32)
written = convert.into("北京", buffer)
assert buffer[:written] == convert.bytes("北京") == b"Bei Jing "

assert convert.with_offsets("A北京😀") == (
    "ABei Jing ", [(0, 1), (1, 5), (5, 10), (10, 10)]
)
assert Transliterator(normalize="NFC").with_offsets("e\u0301") == ("e", [(0, 1), (0, 1)])
```

- `length` counts output code points without materializing the result. Unicode replacement strings and preserved characters can require more bytes than this count.
- `bytes` and `into` use UTF-8 with `surrogatepass` for isolated surrogates. `into` returns the byte count and requires a writable C-contiguous buffer. A short buffer raises `BufferError` before any writes. Avoid concurrent access to the same destination.
- `with_offsets` gives one half-open output range per original input code point. All characters consumed by a phrase share its range. Deleted characters get an empty range. A character expanded by normalization receives the smallest range covering its output.

## Batches and streams

```python
from text_unidecodez import Transliterator, unidecode_batch

convert = Transliterator()

texts = ["café", "北京", "😀"]
assert list(convert.iter(texts)) == ["cafe", "Bei Jing ", ""]
assert list(convert.batches(texts, batch_size=2)) == [["cafe", "Bei Jing "], [""]]
assert unidecode_batch(texts, workers=2) == unidecode_batch(texts)
```

Both processors expose `iter`, `batch` and `batches`. They preserve order and take an iterable of strings. Pass a single string to `unidecode`. `iter` consumes one item at a time. `batches` bounds the number of results per list and defaults to 4,096.

Batch conversion defaults to one worker. Use `workers=2` through `32` for large inputs. For transliteration, the parallel path reads at most 4,096 inputs per internal chunk and can read ahead before reporting an error. Zig workers compute output lengths, then fill private buffers while detached from Python. The calling thread allocates and publishes Python objects. For short strings, thread creation can cost more than the conversion itself. Long single strings also release the GIL during native sizing and conversion.

## Slugs

```python
from text_unidecodez import slugify

assert slugify("  Café 北京!  ") == "cafe-bei-jing"
assert slugify("A & B", separator="_", lowercase=False) == "A_B"
```

`slugify` defaults to NFKC normalization and `errors="ignore"`. It joins runs of ASCII letters and digits with an ASCII separator, lowercases by default, and accepts an optional non-negative `max_length`. It never leaves a partial or trailing separator. The instance method uses the translator's own conversion settings.
