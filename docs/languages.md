# Language profiles

[Documentation](README.md) · [Project overview](../README.md)

Use `romanize` to convert text with a specific writing system or language in mind. For batches, choose the same profile in a [TextProcessor](processing.md#reusable-pipelines).

```python
import text_unidecodez as z

assert z.romanize("北京", "zh") == "bei jing"
assert z.romanize("重庆银行", "zh", tones=True) == "chóng qìng yín háng"
assert z.romanize("重庆市", "zh", dictionary={"重庆市": "Chongqing"}) == "Chongqing"
assert z.romanize("こんにちは", "ja") == "konnichiwa"
assert z.romanize("한글", "ko") == "hangeul"
assert z.romanize("αβγ", "el") == "alpha beta gamma"
assert z.romanize("Москва", language="ru") == "Moskva"
```

The `ascii` profile applies the [original transliteration table](transliteration.md). Other profiles preserve unrelated scripts. Supply a `dictionary` to customize a character or phrase. The longest match wins and user entries override identical built-in keys. Values are inserted literally.

## Coverage and limitations

| Profile | Coverage |
|---|---|
| `zh` | First Unihan Mandarin reading for 44,355 characters and a small set of common phrase exceptions. Use `tones=True` for tone marks. The default retains ü. Use a dictionary for context-dependent readings. |
| `ja` | Hiragana, katakana and halfwidth kana, including common digraphs and doubled consonants. Long vowel marks repeat the vowel. Kanji need dictionary entries. |
| `ko` | Hangul syllables and common sound changes such as liaison and nasalization. Lexical exceptions need dictionary entries. |
| `el` | English names of Greek letters, useful for formulas. |
| `ru` | Letter-based Russian romanization. |

The default separator between consecutive matches is a space for `zh` and `el`, and empty for other profiles. The `ko` and `ascii` profiles do not accept nonempty separators.
