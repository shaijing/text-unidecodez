# Migrating from the flat API

[Documentation](README.md) · [Project overview](../README.md)

The old top-level helpers have been removed. Import `text_unidecodez as z`. In this table, `convert` is a `Transliterator` configured once with any conversion options such as `errors`, `normalize` or `emoji`.

| Former call | Current call |
|---|---|
| `count_emoji(txt)`, `emoji_name(glyph)` | `z.emoji.count(txt)`, `z.emoji.name(glyph)` |
| `demojize(txt)`, `emojize(txt)` | `z.emoji.to_shortcode(txt)`, `z.emoji.from_shortcode(txt)` |
| `unicode_script(c)`, `is_han(c)` | `z.unicode.script(c)`, `z.unicode.script(c) == "Han"` |
| `unicode_lookup(name)`, `lookup(c)` | `z.unicode.lookup(name)`, `convert.lookup(c)` |
| `to_halfwidth(txt)`, `to_fullwidth(txt)` | `z.normalize.width(txt, "half")`, `z.normalize.width(txt, "full")` |
| `normalize_digits(txt)`, `clean_text(txt)` | `z.normalize.digits(txt)`, `z.clean.text(txt)` |
| `pinyin(txt)`, `kana_to_romaji(txt)`, `hangul_to_roman(txt)`, `greek_letter_names(txt)` | `z.romanize(txt, language)` with `"zh"`, `"ja"`, `"ko"` or `"el"`, respectively |
| `Transliterator(mapping=chars, dictionary=phrases)` | `z.Transliterator(dictionary={**chars, **phrases})` |
| `unidecode_len(txt)`, `unidecode_bytes(txt)`, `unidecode_into(txt, buf)` | `convert.length(txt)`, `convert.bytes(txt)`, `convert.into(txt, buf)` |
| `unidecode_with_offsets(txt)`, `unidecode_iter(texts)`, `unidecode_batches(texts, n)` | `convert.with_offsets(txt)`, `convert.iter(texts)`, `convert.batches(texts, n)` |

See the [Python API index](README.md) for the current modules and examples.
