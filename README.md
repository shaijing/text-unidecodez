# text-unidecodez

Unicode transliteration and text processing in Zig for CPython 3.10+. The default `unidecode()` matches `text-unidecode` 1.3. The extension works offline and has no third-party runtime dependencies.

## Get started with uv

We recommend `uv` for installation and development. Source builds require Zig 0.17.1, matching CPython development headers and Git to fetch [ZigForge](https://github.com/shaijing/zigforge). Run these commands from the repository root.

```sh
uv sync --locked
uv run text-unidecodez "你好，世界！"
```

To use the library in another project, see [adding it with uv](docs/development.md#add-the-library-to-another-project).

## Python examples

Start Python with `uv run python` and try the following examples.

```python
import text_unidecodez as z

assert z.unidecode("Straße café") == "Strasse cafe"
assert z.unidecode_batch(["北京", "Москва"]) == ["Bei Jing ", "Moskva"]
assert z.romanize("北京", "zh", tones=True) == "běi jīng"
assert z.emoji.to_shortcode("Hello 😀") == "Hello :grinning_face:"
assert z.slugify("Café 北京") == "cafe-bei-jing"
```

## Documentation

- [Python API index](docs/README.md) · [Migration guide](docs/migration.md)
- [Transliteration and batches](docs/transliteration.md) · [Language profiles](docs/languages.md)
- [Emoji and localized names](docs/emoji.md) · [Unicode and display width](docs/unicode.md)
- [Normalization, cleaning and pipelines](docs/processing.md)
- [Development](docs/development.md) · [Benchmarks](benchmarks/RESULTS.md) · [Changelog](CHANGELOG.md)
