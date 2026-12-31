import unittest

import text_unidecodez as z


class EmojiTests(unittest.TestCase):
    def test_emoji_only_and_compatibility(self):
        self.assertEqual(z.demojize("北京😀"), "北京:grinning_face:")
        self.assertEqual(z.unidecode("北京😀", emoji=True), "Bei Jing :grinning_face:")
        self.assertEqual(z.unidecode("北京😀"), "Bei Jing ")
        self.assertEqual(z.unidecode("😀", emoji=False, errors="preserve"), "😀")
        for text in ("", "abc\0#*123", "café 北京", "\ud800\udfff", "❤\ufe0e", "\U0010ffff"):
            self.assertEqual(z.demojize(text), text)
        with self.assertRaises(TypeError):
            z.demojize(b"abc")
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
                self.assertEqual(z.demojize(glyph), token)
                self.assertEqual(z.lookup(glyph, emoji=True), token)
                self.assertEqual(z.unidecode(glyph, emoji=True, errors="strict"), token)
        self.assertEqual(z.lookup(0x1F600, emoji=True), ":grinning_face:")
        with self.assertRaises(ValueError):
            z.lookup("👩🏽‍💻")
        with self.assertRaises(ValueError):
            z.lookup("😀😀", emoji=True)
        self.assertEqual(z.demojize("👍👍🏽"), ":thumbs_up::thumbs_up_medium_skin_tone:")

    def test_batches_and_buffers(self):
        texts = ["", "abc", "😀", "北京🇨🇳", "❤️", "1️⃣", "🍵" * 9000]
        expected = [z.unidecode(t, emoji=True) for t in texts]
        for workers in (1, 3):
            self.assertEqual(z.unidecode_batch(texts, workers=workers, emoji=True), expected)
        self.assertEqual(list(z.unidecode_iter(texts, emoji=True)), expected)
        chunks = z.unidecode_batches(texts, 2, emoji=True)
        self.assertEqual([text for chunk in chunks for text in chunk], expected)
        for text, result in zip(texts, expected, strict=True):
            self.assertEqual(z.unidecode_len(text, emoji=True), len(result))
            self.assertEqual(z.unidecode_bytes(text, emoji=True), result.encode())
            buf = bytearray(len(result))
            self.assertEqual(z.unidecode_into(text, buf, emoji=True), len(result))
            self.assertEqual(buf, result.encode())
        self.assertEqual(z.slugify("Go🚀", emoji=True), "go-rocket")
        with self.assertRaises(z.UnidecodeError) as caught:
            z.unidecode("🇨🇳\U0010ffff", errors="strict", emoji=True)
        self.assertEqual(caught.exception.index, 2)

    def test_offsets_and_overrides(self):
        text = "a🇨🇳❤️"
        self.assertEqual(
            z.unidecode_with_offsets(text, emoji=True),
            ("a:flag_china::red_heart:", [(0, 1), (1, 13), (1, 13), (13, 24), (13, 24)]),
        )
        tr = z.Transliterator(mapping={"👍": "yes"}, dictionary={"🇨🇳": "CN"}, emoji=True)
        self.assertEqual(tr("👍👍🏽"), "yes:thumbs_up_medium_skin_tone:")
        self.assertEqual(tr.lookup("🇨🇳"), "CN")
        self.assertEqual(tr.with_offsets("🇨🇳"), ("CN", [(0, 2)] * 2))
        self.assertEqual(tr.batch(["🇨🇳", "👍", "❤️"], workers=2), ["CN", "yes", ":red_heart:"])


class EmojiOperationsTests(unittest.TestCase):
    def test_shortcode_boundaries(self):
        self.assertEqual(z.emojize("::grinning_face::red_heart:"), ":😀❤️")
        self.assertEqual(z.emojize(":time:grinning_face:"), ":time😀")
        for value in ("", "plain", ":", "::", ":😀:", ":" + "a" * 10000 + ":", "\ud800:unknown:"):
            self.assertEqual(z.emojize(value), value)
        self.assertEqual(z.emojize("\ud800:grinning_face:\0"), "\ud800😀\0")
        with self.assertRaises(TypeError):
            z.emojize(b":grinning_face:")

    def test_complete_sequences(self):
        glyphs = ["👍🏽", "👩‍💻", "🇨🇳", "❤️", "1️⃣", "👨‍👩‍👧‍👦"]
        text = "中" + "".join(glyphs) + "文"
        self.assertEqual(z.extract_emoji(text), glyphs)
        self.assertEqual(z.count_emoji(text), len(glyphs))
        self.assertEqual(z.emojize(z.demojize(text)), text)
        self.assertEqual(z.remove_emoji(text), "中文")
        self.assertEqual(z.strip_emoji_modifiers("👩🏽‍💻"), "👩‍💻")
        self.assertEqual(z.emojize(":red_heart::missing:"), "❤️:missing:")
        for glyph in glyphs:
            self.assertTrue(z.is_emoji(glyph))
        for text in ("", "ab", "😀😀", "❤︎", "1"):
            self.assertFalse(z.is_emoji(text))
