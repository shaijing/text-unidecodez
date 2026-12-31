# Unicode text and display width

[Documentation](README.md) · [Project overview](../README.md)

## Names, code points and escaping

```python
import text_unidecodez as z

assert z.unicode.name(0x41) == "LATIN CAPITAL LETTER A"
assert z.unicode.lookup("grinning face") == "😀"
assert z.unicode.to_codepoints("中😀") == ["U+4E2D", "U+1F600"]
assert z.unicode.from_codepoints(["U+4E2D", 0x1F600]) == "中😀"
assert z.unicode.unescape(r"中\U0001f600") == "中😀"
assert z.unicode.unescape(z.unicode.escape("café\n")) == "café\n"
assert z.unicode.html_escape("© & €") == "&copy; &amp; &euro;"
assert z.unicode.html_unescape("&copy; &#x1F600;") == "© 😀"
```

`unicode.name` accepts a single character or integer and returns `default` (initially `None`) for unnamed characters. `unicode.lookup` accepts canonical Unicode 18.0 character names case-insensitively. Unknown names, aliases and named sequences raise `KeyError`. Unicode escapes follow Python's `unicode_escape` codec. HTML escaping uses named entities when available and escapes quotes by default.

## Character properties, graphemes and display width

```python
import text_unidecodez as z

assert z.unicode.info("中")["category"] == "Lo"
assert z.unicode.script("中") == "Han"
assert z.unicode.block("中") == "CJK Unified Ideographs"
assert z.unicode.detect_scripts("Hello 世界!") == {"Latin", "Han"}
text = "A👩🏽‍💻中e\u0301"
assert z.unicode.graphemes(text) == ["A", "👩🏽‍💻", "中", "e\u0301"]
assert z.unicode.grapheme_len(text) == 4
assert z.unicode.grapheme_slice(text, 1, 3) == "👩🏽‍💻中"
assert z.unicode.display_width(text) == 6
assert z.unicode.display_width("·", ambiguous=2) == 2
```

`unicode.info` also reports the code point, Unicode name, script, block, East Asian width, UTF-8 byte count, UTF-16 code units and emoji recognition. `unicode.detect_scripts` excludes Common, Inherited and Unknown unless `include_common=True`. Compare the script name directly, for example `z.unicode.script("汉") == "Han"`. The data version is available as `z.unicode.VERSION`.

Grapheme boundaries follow [UAX #29](https://www.unicode.org/reports/tr29/). Slicing supports negative indexes and steps. `unicode.display_width` estimates terminal columns per cluster using [East Asian Width](https://www.unicode.org/reports/tr11/) and emoji presentation. Ambiguous characters take one column by default. Controls including tabs and newlines contribute zero. Actual rendering depends on the terminal and font.

For localized symbol names, see [emoji and localized names](emoji.md#extraction-counting-and-names).
