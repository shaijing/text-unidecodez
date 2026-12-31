import importlib
import inspect
import unittest

import text_unidecodez as z


class PublicApiTests(unittest.TestCase):
    def test_exports(self):
        expected = {
            "emoji",
            "unicode",
            "normalize",
            "clean",
            "unidecode",
            "unidecode_batch",
            "romanize",
            "slugify",
            "TextProcessor",
            "Transliterator",
            "UnidecodeError",
        }
        self.assertEqual(set(z.__all__), expected)
        self.assertEqual({key for key in vars(z) if not key.startswith("_")}, expected)
        for group in (z.emoji, z.unicode, z.normalize, z.clean):
            self.assertIs(importlib.import_module(group.__name__), group)
            self.assertEqual(len(group.__all__), len(set(group.__all__)))
            for name in group.__all__:
                self.assertTrue(hasattr(group, name), name)

    def test_distinct_lookups(self):
        self.assertEqual(z.unicode.lookup("LATIN SMALL LETTER E WITH ACUTE"), "é")
        self.assertEqual(z.Transliterator().lookup("é"), "e")
        self.assertEqual(z.unicode.script("汉"), "Han")
        self.assertEqual(z.emoji.count("é👩🏽‍💻"), 1)
        self.assertEqual(z.romanize("北京", "zh"), "bei jing")
        with self.assertRaises(ValueError):
            z.normalize.width("ABC", "unsupported")

    def test_dictionary_and_streams(self):
        dictionary = {"é": "a", "e\u0301": "b", "é!": "c"}
        translator = z.Transliterator(dictionary=dictionary, normalize="NFC")
        processor = z.TextProcessor(
            language="ascii", dictionary={"é": "b", "é!": "c"}, normalize="NFC"
        )
        for process in (translator, processor):
            texts = ["e\u0301!", "é", "é!é"]
            self.assertEqual(process.batch(texts, workers=2), ["c", "b", "cb"])
            self.assertEqual(list(process.iter(texts)), ["c", "b", "cb"])
            source = iter(texts)
            chunks = process.batches(source, 2, workers=2)
            self.assertEqual(next(chunks), ["c", "b"])
            self.assertEqual(next(source), "é!é")
        with self.assertRaises(TypeError):
            z.Transliterator(mapping={"é": "e"})

    def test_batch_size_validation(self):
        processor = z.Transliterator()
        for size in (0, -1):
            with self.assertRaises(ValueError):
                processor.batches([], size)
        with self.assertRaises(TypeError):
            processor.batches([], 1.5)
        with self.assertRaises(OverflowError):
            processor.batches([], 1 << 100)
        self.assertEqual(list(processor.batches(iter([]), 2)), [])

    def test_iterator_configuration(self):
        class Subclass(z.Transliterator):
            def __call__(self, txt):
                return txt.upper()

        for convert in (
            z.Transliterator(),
            z.Transliterator(emoji=True),
            z.Transliterator(normalize="NFKC"),
            z.Transliterator({"a": "hello"}),
            z.TextProcessor(language="ascii", casefold=True),
            Subclass(),
        ):
            values = ["a", "ABC", "①", "😀"]
            self.assertEqual(list(convert.iter(values)), [convert(x) for x in values])

    def test_cleaning_options(self):
        options = set(inspect.signature(z.clean.text).parameters) - {"txt"}
        self.assertEqual(
            options,
            set(inspect.signature(z.TextProcessor).parameters)
            - {"language", "tones", "separator", "dictionary"},
        )
        text = "\ufeffＨｅｌｌｏ\x00 😀"
        self.assertEqual(
            z.clean.text(text, width="half", emoji="remove", whitespace="normalize"), "Hello"
        )
        self.assertEqual(z.TextProcessor()(text), text)
