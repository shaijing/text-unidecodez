# Normalization and text cleaning

[Documentation](README.md) · [Project overview](../README.md)

## Selective conversions

Use individual functions to keep unrelated compatibility characters intact.

```python
from text_unidecodez import normalize

assert normalize.width("ＡⅣ½①", "half") == "AⅣ½①"
assert normalize.digits("٣½") == "3½"
```

| Function | Input | Result |
|---|---|---|
| `normalize.width(txt, "half")` | `Ａ１　ガ` | `A1 ｶﾞ` |
| `normalize.width(txt, "full")` | `A1 ｶﾞ` | `Ａ１　ガ` |
| `normalize.digits` | `١٢٣४５½` | `12345½` |
| `normalize.fractions` | `½ ⅞` | `1/2 7/8` |
| `normalize.superscripts` | `m²` | `m2` |
| `normalize.subscripts` | `H₂O` | `H2O` |
| `normalize.circled` | `①②③` | `123` |
| `normalize.roman` | `ⅣⅫ` | `IVXII` |
| `normalize.math` | `𝐇𝐞𝐥𝐥𝐨` | `Hello` |
| `normalize.units` | `㎏` | `kg` |
| `normalize.ligatures` | `ﬁ ﬃ` | `fi ffi` |
| `normalize.strip_diacritics` | `café` | `cafe` |
| `normalize.casefold` | `Straße` | `strasse` |
| `normalize.currency` | `€10` | `EUR10` |

`normalize.strip_diacritics` removes marks with a nonzero canonical combining class after decomposition. This can change meaning in many languages. `normalize.currency_code` looks up one supported currency symbol. Both currency functions use fixed conventions for ambiguous symbols, including `$` for USD, `¥` for JPY and `￥` for CNY.

## Cleaning a single string

`clean.text` removes a leading BOM and control characters by default. It accepts the cleanup options in steps 1–4 of the [pipeline](#reusable-pipelines).

Standalone helpers include `clean.remove_bom`, `clean.remove_controls`, `clean.remove_zero_width`, `clean.remove_categories`, `normalize.quotes`, `normalize.dashes`, `normalize.punctuation`, `normalize.newlines` and `normalize.whitespace`. Controls preserve common whitespace unless `keep_whitespace=False`. Zero-width removal keeps joiners unless `joiners=True`. For example, `clean.remove_categories(text, ["P", "Sc"])` removes punctuation and currency symbols.

## Reusable pipelines

```python
from text_unidecodez import TextProcessor, clean

assert clean.text("\ufeffHello\x00\tworld") == "Hello\tworld"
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
5. Apply the optional [language profile](languages.md) with its `tones`, `separator` and `dictionary` settings.

[Batch methods](transliteration.md#batches-and-streams) preserve order. With multiple workers, language profiles use native workers after cleanup. Cleanup-only batches use a Python thread pool. Use `batches` to bound memory when processing a large iterable.
