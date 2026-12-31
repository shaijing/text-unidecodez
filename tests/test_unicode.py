import unittest

import text_unidecodez as z


class ConversionTests(unittest.TestCase):
    def test_width(self):
        self.assertEqual(z.normalize.width("ＡＢＣ１２３　ガパ", "half"), "ABC123 ｶﾞﾊﾟ")
        self.assertEqual(z.normalize.width("ABC123 ｶﾞﾊﾟ", "full"), "ＡＢＣ１２３　ガパ")
        self.assertEqual(z.normalize.width("ＡⅣ½①", "half"), "AⅣ½①")

    def test_native_translation_boundaries(self):
        self.assertEqual(z.normalize.width("ABC ｶﾞ🦊", "full"), "ＡＢＣ　ガ🦊")
        self.assertEqual(z.normalize.fractions("1⁄2"), "1/2")
        self.assertEqual(z.normalize.digits("١٢٣𠀀４５\ud800\0" * 2048), "123𠀀45\ud800\0" * 2048)
        self.assertEqual(z.emoji.strip_modifiers("🏻🏿"), "")
        with self.assertRaises(TypeError):
            z.normalize.digits(b"12")

    def test_selective(self):
        for fn, value, expected in (
            (z.normalize.digits, "١٢٣४５½", "12345½"),
            (z.normalize.fractions, "½ ¼ ⅞", "1/2 1/4 7/8"),
            (z.normalize.superscripts, "m²⁻¹ H₂", "m2−1 H₂"),
            (z.normalize.subscripts, "H₂O²", "H2O²"),
            (z.normalize.math, "𝐇𝐞𝐥𝐥𝐨", "Hello"),
            (z.normalize.circled, "①②③", "123"),
            (z.normalize.roman, "ⅣⅫ", "IVXII"),
            (z.normalize.ligatures, "ﬁ ﬂ ﬃ", "fi fl ffi"),
            (z.normalize.units, "㎏", "kg"),
            (z.normalize.strip_diacritics, "café naïve ❤️", "cafe naive ❤️"),
            (z.normalize.casefold, "Straße", "strasse"),
        ):
            with self.subTest(fn=fn):
                self.assertEqual(fn(value), expected)


class EncodingTests(unittest.TestCase):
    def test_names(self):
        for ch in "中α😀\U00017000\U0001faeb":
            self.assertEqual(z.unicode.lookup(z.unicode.name(ch)), ch)
        self.assertIsNone(z.unicode.name(0))
        self.assertEqual(z.unicode.name("\ud800", "none"), "none")
        with self.assertRaises(KeyError):
            z.unicode.lookup("INVALID NAME")

    def test_algorithmic_names(self):
        self.assertEqual(z.unicode.name(0x3D000), "SMALL SEAL CHARACTER-3D000")
        self.assertEqual(z.unicode.lookup("cjk unified ideograph-4e00"), "一")
        self.assertIsNone(z.unicode.name(0x10FFFF))
        for name in (
            "CJK UNIFIED IDEOGRAPH-",
            "CJK UNIFIED IDEOGRAPH-004E00",
            "TANGUT IDEOGRAPH-4E00",
            "SMALL SEAL CHARACTER-3FC40",
            "A\x00",
        ):
            with self.assertRaises(KeyError):
                z.unicode.lookup(name)

    def test_encoding(self):
        text = "中\n🙂\0é\ud800\\u1234"
        self.assertEqual(z.unicode.from_codepoints(z.unicode.to_codepoints(text)), text)
        self.assertEqual(z.unicode.from_codepoints(["U+4F60", 0x597D]), "你好")
        self.assertEqual(z.unicode.unescape(z.unicode.escape(text)), text)
        self.assertEqual(z.unicode.unescape(r"中文\u00e9\U0001f600"), "中文é😀")
        self.assertEqual(z.unicode.html_escape("© & €"), "&copy; &amp; &euro;")
        self.assertEqual(z.unicode.html_unescape("&copy; &amp; &#x1F600;"), "© & 😀")
        with self.assertRaises(ValueError):
            z.unicode.from_codepoints(["U+110000"])
        with self.assertRaises(ValueError):
            z.unicode.unescape(r"\u123")


class CleaningTests(unittest.TestCase):
    def test_cleaning(self):
        self.assertEqual(z.clean.text("\ufeffa\x00\tb\n"), "a\tb\n")
        self.assertEqual(z.clean.remove_zero_width("A\u200b👩‍💻❤️"), "A👩‍💻❤️")
        self.assertEqual(z.clean.remove_zero_width("a\u200cb", joiners=True), "ab")
        self.assertEqual(z.clean.remove_categories("a$#1…", ["P", "Sc"]), "a1")
        self.assertEqual(
            z.normalize.whitespace("a　 b\r\n c\u2028d", keep_newlines=True), "a b\nc\nd"
        )
        text = z.clean.text(
            "Ｈｅｌｌｏ\u200b　“World”——😀",
            width="half",
            remove_zero_width=True,
            whitespace="normalize",
            punctuation="ascii",
            emoji="remove",
        )
        self.assertEqual(text, 'Hello "World"--')
        self.assertEqual(z.clean.text("A  👩‍💻"), "A  👩‍💻")
        with self.assertRaises(ValueError):
            z.clean.text("abc", width="bad")


class PropertyTests(unittest.TestCase):
    def test_properties(self):
        self.assertEqual(
            z.unicode.info("中"),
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
        self.assertEqual(z.unicode.detect_scripts("Hello 世界! 123"), {"Latin", "Han"})
        self.assertEqual(z.unicode.info("😀")["utf16_length"], 2)
        self.assertEqual(z.unicode.block("A"), "Basic Latin")
        self.assertEqual(z.unicode.script(0x10FFFF), "Unknown")
        for c, script in zip(
            "漢aαЯعあア한",
            ("Han", "Latin", "Greek", "Cyrillic", "Arabic", "Hiragana", "Katakana", "Hangul"),
            strict=True,
        ):
            self.assertEqual(z.unicode.script(c), script)
        self.assertEqual(z.unicode.script("!"), "Common")
        self.assertEqual(z.unicode.symbol_name("A"), "latin capital letter a")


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
                self.assertEqual(z.unicode.graphemes(text), case)
                self.assertEqual(z.unicode.grapheme_len(text), len(case))

    def test_slice_width(self):
        s = "A👩🏽‍💻中e\u0301"
        self.assertEqual(z.unicode.grapheme_slice(s, 0, 2), "A👩🏽‍💻")
        self.assertEqual(z.unicode.grapheme_slice(s, -2, None), "中e\u0301")
        self.assertEqual(z.unicode.grapheme_slice(s, None, None, -1), "e\u0301中👩🏽‍💻A")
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
            self.assertEqual(z.unicode.display_width(text), width)
        self.assertEqual(z.unicode.display_width("·", ambiguous=2), 2)
        self.assertEqual(z.unicode.display_width("·"), 1)


class NameTests(unittest.TestCase):
    def test_locales(self):
        self.assertEqual(z.emoji.name("😀"), "grinning face")
        self.assertEqual(z.emoji.name("😀", "zh-CN"), "嘿嘿")
        self.assertEqual(z.emoji.name("😀", "zh_TW"), "笑臉")
        self.assertEqual(z.emoji.name("❤️", "zh"), "红心")
        self.assertEqual(z.emoji.name("👩🏽‍💻", "zh"), "女程序员: 中等肤色")
        self.assertEqual(z.unicode.symbol_name("∞"), "infinity")
        self.assertEqual(z.unicode.symbol_name("€", "zh"), "欧元符号")
        for lang in z.emoji.LANGUAGES:
            self.assertTrue(z.emoji.name("🇨🇳", lang))
        with self.assertRaises(ValueError):
            z.emoji.name("abc")
        with self.assertRaises(ValueError):
            z.emoji.name("❤️", "unknown")
