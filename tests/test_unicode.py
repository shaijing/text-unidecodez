import unittest

import text_unidecodez as z


class ConversionTests(unittest.TestCase):
    def test_width(self):
        self.assertEqual(z.to_halfwidth("ＡＢＣ１２３　ガパ"), "ABC123 ｶﾞﾊﾟ")
        self.assertEqual(z.to_fullwidth("ABC123 ｶﾞﾊﾟ"), "ＡＢＣ１２３　ガパ")
        self.assertEqual(z.to_halfwidth("ＡⅣ½①"), "AⅣ½①")

    def test_native_translation_boundaries(self):
        self.assertEqual(z.to_fullwidth("ABC ｶﾞ🦊"), "ＡＢＣ　ガ🦊")
        self.assertEqual(z.normalize_fractions("1⁄2"), "1/2")
        self.assertEqual(z.normalize_digits("١٢٣𠀀４５\ud800\0" * 2048), "123𠀀45\ud800\0" * 2048)
        self.assertEqual(z.strip_emoji_modifiers("🏻🏿"), "")
        with self.assertRaises(TypeError):
            z.normalize_digits(b"12")

    def test_selective(self):
        for fn, value, expected in (
            (z.normalize_digits, "١٢٣४５½", "12345½"),
            (z.normalize_fractions, "½ ¼ ⅞", "1/2 1/4 7/8"),
            (z.normalize_superscripts, "m²⁻¹ H₂", "m2−1 H₂"),
            (z.normalize_subscripts, "H₂O²", "H2O²"),
            (z.normalize_math, "𝐇𝐞𝐥𝐥𝐨", "Hello"),
            (z.normalize_circled, "①②③", "123"),
            (z.normalize_roman, "ⅣⅫ", "IVXII"),
            (z.expand_ligatures, "ﬁ ﬂ ﬃ", "fi fl ffi"),
            (z.normalize_units, "㎏", "kg"),
            (z.strip_diacritics, "café naïve ❤️", "cafe naive ❤️"),
            (z.casefold, "Straße", "strasse"),
        ):
            with self.subTest(fn=fn):
                self.assertEqual(fn(value), expected)


class EncodingTests(unittest.TestCase):
    def test_names(self):
        for ch in "中α😀\U00017000\U0001faeb":
            self.assertEqual(z.unicode_lookup(z.unicode_name(ch)), ch)
        self.assertIsNone(z.unicode_name(0))
        self.assertEqual(z.unicode_name("\ud800", "none"), "none")
        with self.assertRaises(KeyError):
            z.unicode_lookup("INVALID NAME")

    def test_algorithmic_names(self):
        self.assertEqual(z.unicode_name(0x3D000), "SMALL SEAL CHARACTER-3D000")
        self.assertEqual(z.unicode_lookup("cjk unified ideograph-4e00"), "一")
        self.assertIsNone(z.unicode_name(0x10FFFF))
        for name in (
            "CJK UNIFIED IDEOGRAPH-",
            "CJK UNIFIED IDEOGRAPH-004E00",
            "TANGUT IDEOGRAPH-4E00",
            "SMALL SEAL CHARACTER-3FC40",
            "A\x00",
        ):
            with self.assertRaises(KeyError):
                z.unicode_lookup(name)

    def test_encoding(self):
        text = "中\n🙂\0é\ud800\\u1234"
        self.assertEqual(z.from_codepoints(z.to_codepoints(text)), text)
        self.assertEqual(z.from_codepoints(["U+4F60", 0x597D]), "你好")
        self.assertEqual(z.unicode_unescape(z.unicode_escape(text)), text)
        self.assertEqual(z.unicode_unescape(r"中文\u00e9\U0001f600"), "中文é😀")
        self.assertEqual(z.html_escape("© & €"), "&copy; &amp; &euro;")
        self.assertEqual(z.html_unescape("&copy; &amp; &#x1F600;"), "© & 😀")
        with self.assertRaises(ValueError):
            z.from_codepoints(["U+110000"])
        with self.assertRaises(ValueError):
            z.unicode_unescape(r"\u123")


class CleaningTests(unittest.TestCase):
    def test_cleaning(self):
        self.assertEqual(z.clean_text("\ufeffa\x00\tb\n"), "a\tb\n")
        self.assertEqual(z.remove_zero_width("A\u200b👩‍💻❤️"), "A👩‍💻❤️")
        self.assertEqual(z.remove_zero_width("a\u200cb", joiners=True), "ab")
        self.assertEqual(z.remove_categories("a$#1…", ["P", "Sc"]), "a1")
        self.assertEqual(
            z.normalize_whitespace("a　 b\r\n c\u2028d", keep_newlines=True), "a b\nc\nd"
        )
        text = z.clean_text(
            "Ｈｅｌｌｏ\u200b　“World”——😀",
            width="half",
            remove_zero_width=True,
            whitespace="normalize",
            punctuation="ascii",
            emoji="remove",
        )
        self.assertEqual(text, 'Hello "World"--')
        self.assertEqual(z.clean_text("A  👩‍💻"), "A  👩‍💻")
        with self.assertRaises(ValueError):
            z.clean_text("abc", width="bad")


class PropertyTests(unittest.TestCase):
    def test_properties(self):
        self.assertEqual(
            z.unicode_info("中"),
            {
                "character": "中",
                "codepoint": "U+4E2D",
                "name": "CJK UNIFIED IDEOGRAPH-4E2D",
                "category": "Lo",
                "script": "Han",
                "block": "CJK Unified Ideographs",
                "east_asian_width": "W",
                "utf8_length": 3,
                "utf16_length": 1,
                "is_emoji": False,
            },
        )
        self.assertEqual(z.detect_scripts("Hello 世界! 123"), {"Latin", "Han"})
        self.assertEqual(z.unicode_info("😀")["utf16_length"], 2)
        self.assertEqual(z.unicode_block("A"), "Basic Latin")
        self.assertEqual(z.unicode_script(0x10FFFF), "Unknown")
        for c, test in zip(
            "漢aαЯعあア한",
            (
                z.is_han,
                z.is_latin,
                z.is_greek,
                z.is_cyrillic,
                z.is_arabic,
                z.is_hiragana,
                z.is_katakana,
                z.is_hangul,
            ),
            strict=True,
        ):
            self.assertTrue(test(c))
            self.assertFalse(test("!"))


class GraphemeTests(unittest.TestCase):
    def test_unicode_conformance(self):
        import gzip
        import json
        from pathlib import Path

        cases = json.loads(
            gzip.decompress(
                Path(__file__).with_name("data").joinpath("graphemes.json.gz").read_bytes()
            )
        )
        self.assertEqual(len(cases), 853)
        for i, case in enumerate(cases):
            text = "".join(case)
            with self.subTest(i=i):
                self.assertEqual(z.graphemes(text), case)
                self.assertEqual(z.grapheme_len(text), len(case))

    def test_slice_width(self):
        s = "A👩🏽‍💻中e\u0301"
        self.assertEqual(z.grapheme_slice(s, 0, 2), "A👩🏽‍💻")
        self.assertEqual(z.grapheme_slice(s, -2, None), "中e\u0301")
        self.assertEqual(z.grapheme_slice(s, None, None, -1), "e\u0301中👩🏽‍💻A")
        for text, width in [
            ("", 0),
            (s, 6),
            ("Hello世界", 9),
            ("👨‍👩‍👧‍👦", 2),
            ("1️⃣", 2),
            ("🇨🇳", 2),
            ("\r\n\t", 0),
            ("\u0301", 0),
            ("❤️", 2),
        ]:
            self.assertEqual(z.display_width(text), width)
        self.assertEqual(z.display_width("·", ambiguous=2), 2)
        self.assertEqual(z.display_width("·"), 1)


class NameTests(unittest.TestCase):
    def test_locales(self):
        self.assertEqual(z.emoji_name("😀"), "grinning face")
        self.assertEqual(z.emoji_name("😀", "zh-CN"), "嘿嘿")
        self.assertEqual(z.emoji_name("😀", "zh_TW"), "笑臉")
        self.assertEqual(z.emoji_name("❤️", "zh"), "红心")
        self.assertEqual(z.emoji_name("👩🏽‍💻", "zh"), "女程序员: 中等肤色")
        self.assertEqual(z.symbol_name("∞"), "infinity")
        self.assertEqual(z.symbol_name("€", "zh"), "欧元符号")
        for lang in z.NAME_LANGUAGES:
            self.assertTrue(z.emoji_name("🇨🇳", lang))
        with self.assertRaises(ValueError):
            z.emoji_name("abc")
        with self.assertRaises(ValueError):
            z.emoji_name("❤️", "unknown")
