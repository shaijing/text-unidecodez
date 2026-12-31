import unittest

import text_unidecodez as z

default = z.Transliterator()
with_emoji = z.Transliterator(emoji=True)


class EmojiTests(unittest.TestCase):
    def test_emoji_only_and_compatibility(self):
        self.assertEqual(z.emoji.to_shortcode("北京😀"), "北京:grinning_face:")
        self.assertEqual(z.unidecode("北京😀", emoji=True), "Bei Jing :grinning_face:")
        self.assertEqual(z.unidecode("北京😀"), "Bei Jing ")
        self.assertEqual(z.unidecode("😀", emoji=False, errors="preserve"), "😀")
        for text in ("", "abc\0#*123", "café 北京", "\ud800\udfff", "❤\ufe0e", "\U0010ffff"):
            self.assertEqual(z.emoji.to_shortcode(text), text)
        with self.assertRaises(TypeError):
            z.emoji.to_shortcode(b"abc")
        with self.assertRaises(TypeError):
            z.unidecode("x", emoji="yes")

    def test_sequences(self):
        for glyph, code in [
            ("❤", "red_heart"),
            ("❤️", "red_heart"),
            ("❤️‍🔥", "heart_on_fire"),
            ("👩🏽‍💻", "woman_technologist_medium_skin_tone"),
            ("👨‍👩‍👧‍👦", "family_man_woman_girl_boy"),
            ("🏳️‍🌈", "rainbow_flag"),
            ("🇨🇳", "flag_china"),
            ("1️⃣", "keycap_1"),
            ("#\u20e3", "keycap_hash"),
            ("*️⃣", "keycap_asterisk"),
            ("\U0001faeb", "cracking_face"),
        ]:
            with self.subTest(glyph=glyph):
                token = f":{code}:"
                self.assertEqual(z.emoji.to_shortcode(glyph), token)
                self.assertEqual(with_emoji.lookup(glyph), token)
                self.assertEqual(z.unidecode(glyph, emoji=True, errors="strict"), token)
        self.assertEqual(with_emoji.lookup(0x1F600), ":grinning_face:")
        with self.assertRaises(ValueError):
            default.lookup("👩🏽‍💻")
        with self.assertRaises(ValueError):
            with_emoji.lookup("😀😀")
        self.assertEqual(z.emoji.to_shortcode("👍👍🏽"), ":thumbs_up::thumbs_up_medium_skin_tone:")

    def test_batches_and_buffers(self):
        texts = ["", "abc", "😀", "北京🇨🇳", "❤️", "1️⃣", "🍵" * 9000]
        expected = [z.unidecode(t, emoji=True) for t in texts]
        for workers in (1, 3):
            self.assertEqual(z.unidecode_batch(texts, workers=workers, emoji=True), expected)
        self.assertEqual(list(with_emoji.iter(texts)), expected)
        chunks = with_emoji.batches(texts, 2)
        self.assertEqual([text for chunk in chunks for text in chunk], expected)
        for text, result in zip(texts, expected, strict=True):
            self.assertEqual(with_emoji.length(text), len(result))
            self.assertEqual(with_emoji.bytes(text), result.encode())
            buf = bytearray(len(result))
            self.assertEqual(with_emoji.into(text, buf), len(result))
            self.assertEqual(buf, result.encode())
        self.assertEqual(z.slugify("Go🚀", emoji=True), "go-rocket")
        with self.assertRaises(z.UnidecodeError) as caught:
            z.unidecode("🇨🇳\U0010ffff", errors="strict", emoji=True)
        self.assertEqual(caught.exception.index, 2)

    def test_offsets_and_overrides(self):
        text = "a🇨🇳❤️"
        self.assertEqual(
            with_emoji.with_offsets(text),
            ("a:flag_china::red_heart:", [(0, 1), (1, 13), (1, 13), (13, 24), (13, 24)]),
        )
        tr = z.Transliterator(dictionary={"👍": "yes", "🇨🇳": "CN"}, emoji=True)
        self.assertEqual(tr("👍👍🏽"), "yes:thumbs_up_medium_skin_tone:")
        self.assertEqual(tr.lookup("🇨🇳"), "CN")
        self.assertEqual(tr.with_offsets("🇨🇳"), ("CN", [(0, 2)] * 2))
        self.assertEqual(tr.batch(["🇨🇳", "👍", "❤️"], workers=2), ["CN", "yes", ":red_heart:"])


class EmojiOperationsTests(unittest.TestCase):
    def test_shortcode_boundaries(self):
        self.assertEqual(z.emoji.from_shortcode("::grinning_face::red_heart:"), ":😀❤️")
        self.assertEqual(z.emoji.from_shortcode(":time:grinning_face:"), ":time😀")
        for value in ("", "plain", ":", "::", ":😀:", ":" + "a" * 10000 + ":", "\ud800:unknown:"):
            self.assertEqual(z.emoji.from_shortcode(value), value)
        self.assertEqual(z.emoji.from_shortcode("\ud800:grinning_face:\0"), "\ud800😀\0")
        with self.assertRaises(TypeError):
            z.emoji.from_shortcode(b":grinning_face:")

    def test_complete_sequences(self):
        glyphs = ["👍🏽", "👩‍💻", "🇨🇳", "❤️", "1️⃣", "👨‍👩‍👧‍👦"]
        text = "中" + "".join(glyphs) + "文"
        self.assertEqual(z.emoji.extract(text), glyphs)
        self.assertEqual(z.emoji.count(text), len(glyphs))
        self.assertEqual(z.emoji.from_shortcode(z.emoji.to_shortcode(text)), text)
        self.assertEqual(z.emoji.remove(text), "中文")
        self.assertEqual(z.emoji.strip_modifiers("👩🏽‍💻"), "👩‍💻")
        self.assertEqual(z.emoji.from_shortcode(":red_heart::missing:"), "❤️:missing:")
        for glyph in glyphs:
            self.assertTrue(z.emoji.is_emoji(glyph))
        for text in ("", "ab", "😀😀", "❤︎", "1"):
            self.assertFalse(z.emoji.is_emoji(text))
