import unittest

import text_unidecodez as z


class LanguageTests(unittest.TestCase):
    def test_mandarin(self):
        self.assertEqual(z.romanize("北京", "zh"), "bei jing")
        self.assertEqual(z.romanize("北京女绿", "zh", tones=True), "běi jīng nǚ lǜ")
        self.assertEqual(
            z.romanize("重庆银行，音乐 女绿", "zh", separator="-"),
            "chong-qing-yin-hang，yin-yue nü-lü",
        )
        self.assertEqual(z.romanize("A北京! 😀𠀀", "zh", separator=""), "Abeijing! 😀he")
        self.assertEqual(z.romanize("重庆市", "zh", dictionary={"重庆市": "CQ"}), "CQ")
        self.assertEqual(z.romanize("北京", "zh", dictionary={"北": "N"}), "N jing")

        self.assertEqual(z.romanize("北京人", "zh", dictionary={"京": ""}), "bei ren")

    def test_kana(self):
        self.assertEqual(z.romanize("こんにちは、東京！", "ja"), "konnichiwa、東京！")
        self.assertEqual(
            z.romanize("キャット しんよう マッチ ﾗｰﾒﾝ", "ja"), "kyatto shin'you matchi raamen"
        )
        self.assertEqual(z.romanize("コーヒー", "ja", dictionary={"コーヒー": "coffee"}), "coffee")

    def test_hangul(self):
        self.assertEqual(
            z.romanize("한글 한국어 서울 같이 신라", "ko"), "hangeul hangugeo seoul gachi silla"
        )
        self.assertEqual(z.romanize("한글 🇰🇷", "ko"), "hangeul 🇰🇷")

        self.assertEqual(z.romanize("한국어", "ko", dictionary={"한국": "KR"}), "KReo")
        self.assertEqual(z.romanize("한국어", "ko", dictionary={"어": "!"}), "hanguk!")

    def test_other_languages(self):
        self.assertEqual(z.romanize("Привет, мир!", "ru"), "Privet, mir!")
        self.assertEqual(z.romanize("αβγ Σς", "el"), "alpha beta gamma sigma sigma")
        self.assertEqual(z.romanize("αβ!世界", "el", separator="➡"), "alpha➡beta!世界")
        self.assertEqual(z.romanize("北京", "ascii"), z.unidecode("北京"))
        self.assertEqual(z.normalize.currency("€5 + ₹10"), "EUR5 + INR10")
        self.assertEqual(z.normalize.currency_code("€"), "EUR")
        with self.assertRaises(ValueError):
            z.normalize.currency_code("?")

    def test_invalid_options(self):
        for opts in (
            {"language": "unknown"},
            {"tones": True},
            {"language": "ko", "separator": "."},
            {"language": "ru", "tones": True},
            {"language": "zh", "dictionary": {"": "bad"}},
        ):
            with self.assertRaises(ValueError):
                z.TextProcessor(**opts)
        with self.assertRaises(TypeError):
            z.romanize("a", "zh", dictionary={1: "bad"})


class ProcessorTests(unittest.TestCase):
    def test_pipeline(self):
        p = z.TextProcessor(
            normalize="NFKC",
            width="half",
            digits="ascii",
            diacritics="strip",
            emoji="shortcode",
            whitespace="normalize",
            punctuation="ascii",
            remove_controls=True,
        )
        self.assertEqual(p("Ｈｅｌｌｏ　café 😀"), "Hello cafe :grinning_face:")
        self.assertEqual(p("①\0  عرب ١٢٣——！"), "1 عرب 123--!")
        self.assertEqual(z.TextProcessor()("  Ｈ\n 😀\x00"), "  Ｈ\n 😀\x00")

    def test_dictionary_snapshot(self):
        entries = {"重庆市": "Chongqing", "AB": "Hello"}
        p = z.TextProcessor(language="zh", dictionary=entries, emoji="remove", width="half")
        entries.clear()
        self.assertEqual(p("ＡＢ😀重庆市"), "Hello Chongqing")
        self.assertEqual(p.batch(["AB", "重庆市"], workers=2), ["Hello", "Chongqing"])

    def test_streaming(self):
        texts = ["", "重庆银行", "Hi 😀", "한글", "x" * 9000, "αβγ", "北京" * 4200, "\ud800"]
        for lang in (None, "zh", "ko", "ja", "el", "ru", "ascii"):
            processor = z.TextProcessor(language=lang, tones=lang == "zh", emoji="shortcode")
            expected = [processor(t) for t in texts]
            self.assertEqual(processor.batch(iter(texts), workers=3), expected)
            self.assertEqual(list(processor.iter(texts)), expected)
            self.assertEqual(
                list(processor.batches(texts, 3, workers=2)),
                [expected[i : i + 3] for i in range(0, len(texts), 3)],
            )
        it = iter(["a", "b"])
        self.assertEqual(next(z.TextProcessor().iter(it)), "a")
        self.assertEqual(next(it), "b")

    def test_invalid_batches(self):
        processor = z.TextProcessor(language="zh")
        with self.assertRaises(TypeError):
            processor.batch("hello")
        with self.assertRaises(TypeError):
            processor.batch(["hi", None], workers=2)
        with self.assertRaises(ValueError):
            processor.batch([], workers=0)
        with self.assertRaises(ValueError):
            processor.batches([], 0)
