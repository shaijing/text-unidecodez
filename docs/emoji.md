# Emoji and localized names

[Documentation](README.md) · [Project overview](../README.md)

## Shortcodes

Use `emoji.to_shortcode` to replace emoji while preserving the rest of the text. Pass `emoji=True` to transliterate the surrounding text as well. Both use a built-in index and work offline without a user-supplied mapping.

```python
from text_unidecodez import Transliterator, emoji, unidecode, unidecode_batch

assert emoji.to_shortcode("北京😀") == "北京:grinning_face:"
assert unidecode("北京😀", emoji=True) == "Bei Jing :grinning_face:"
assert Transliterator(emoji=True).lookup("👩🏽‍💻") == ":woman_technologist_medium_skin_tone:"
assert unidecode_batch(["🇨🇳", "❤️"], emoji=True) == [":flag_china:", ":red_heart:"]
assert unidecode("北京😀") == "Bei Jing "
```

The shortcodes are generated from English names in the [Unicode Emoji 18.0 data](https://www.unicode.org/Public/18.0.0/emoji/emoji-test.txt). The library lowercases the names, simplifies accents, and joins words with underscores. Shortcodes can differ from aliases used by chat apps. Both qualified and unqualified forms are recognized, including bare symbols such as ©. An explicit text presentation selector (U+FE0E) suppresses emoji matching.

The `emoji` option also works with `Transliterator`, streams, buffers, offsets, and slugs. Normalization runs first. The longest matching sequence wins, with custom mappings taking priority on ties. Every code point in a recognized sequence shares its output span. Unrecognized code points follow the selected error policy during transliteration.

## Extraction, counting and names

```python
import text_unidecodez as z

assert z.emoji.from_shortcode(":red_heart: :unknown:") == "❤️ :unknown:"
assert z.emoji.extract("A👩🏽‍💻B🇨🇳") == ["👩🏽‍💻", "🇨🇳"]
assert z.emoji.count("👨‍👩‍👧‍👦😀") == 2
assert z.emoji.is_emoji("👩🏽‍💻") and not z.emoji.is_emoji("😀😀")
assert z.emoji.remove("Hello😀!") == "Hello!"
assert z.emoji.strip_modifiers("👩🏽‍💻") == "👩‍💻"
assert z.emoji.name("😀", lang="zh") == "嘿嘿"
assert z.unicode.symbol_name("∞") == "infinity"
assert z.unicode.symbol_name("€", "zh") == "欧元符号"
```

Extraction preserves input spelling. When multiple spellings share a shortcode, `emoji.from_shortcode` returns the fully qualified form. Shortcodes always use English. Localized names use CLDR annotations and fall back to English, then the shortcode or Unicode character name. `emoji.LANGUAGES` contains `en`, `zh`, `zh-Hant`, `ja`, `ko`, `fr`, `de`, `es`, `it`, `pt`, `ru`, `ar` and `hi`. Regional tags such as `zh-TW` select the corresponding supported locale.

For grapheme boundaries and terminal columns, see [Unicode text and display width](unicode.md#character-properties-graphemes-and-display-width).
