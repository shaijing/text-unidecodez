# Python API

[Project overview and installation](../README.md) · [Migration guide](migration.md) · [Development](development.md)

The examples use `import text_unidecodez as z`. You can also import each module directly, as in `from text_unidecodez import emoji`.

| Task | Entry point |
|---|---|
| [Transliterate one string or a batch](transliteration.md) | `z.unidecode(txt)`, `z.unidecode_batch(texts)` |
| [Use a dictionary, write bytes or track offsets](transliteration.md#custom-mappings-and-phrases) | `convert = z.Transliterator(dictionary={"北京": "Beijing"})` |
| [Select a language](languages.md) | `z.romanize("北京", "zh")` |
| [Create an ASCII slug](transliteration.md#slugs) | `z.slugify(txt)` |
| [Work with emoji](emoji.md) | `z.emoji.count(txt)`, `z.emoji.name("😀", "zh")` |
| [Inspect characters, encode text or measure width](unicode.md) | `z.unicode.script("汉")`, `z.unicode.display_width(txt)` |
| [Convert selected character forms](processing.md#selective-conversions) | `z.normalize.width(txt, "half")`, `z.normalize.digits(txt)` |
| [Clean up text](processing.md#cleaning-a-single-string) | `z.clean.text(txt)`, `z.clean.remove_controls(txt)` |
| [Reuse a pipeline](processing.md#reusable-pipelines) | `process = z.TextProcessor(whitespace="normalize", language="zh")` |

## Common questions

- [How do I handle characters with no mapping?](transliteration.md#choosing-a-conversion-policy)
- [How do I write to an existing buffer or track output positions?](transliteration.md#output-buffers-and-offsets)
- [How do I process an iterable in bounded batches?](transliteration.md#batches-and-streams)
- [Which languages and writing systems are supported?](languages.md#coverage-and-limitations)
- [How do I build wheels for another platform?](development.md#cross-platform-wheels)
- [How do I use ZigForge in another package?](https://github.com/shaijing/zigforge/blob/main/docs/build.md)
- [How do I regenerate the data tables?](development.md#regenerate-and-verify-the-tables)
- [Where are the benchmark results?](../benchmarks/RESULTS.md)
