import inspect
import unittest

from text_unidecodez import unidecode

try:
    from text_unidecode import unidecode as reference
except ModuleNotFoundError:
    reference = None


class UnidecodeTests(unittest.TestCase):
    def test_native_function(self):
        self.assertTrue(inspect.isbuiltin(unidecode))
        self.assertEqual(unidecode.__module__, "text_unidecodez._native")
        self.assertEqual(unidecode(txt="Москва"), "Moskva")

    def test_unicode_kinds(self):
        cases = {
            "": "",
            "ASCII\0\n\t": "ASCII\0\n\t",
            "Straße Æsir ß": "Strasse AEsir ss",
            "你好，世界！": "Ni Hao ,Shi Jie !",
            "한글": "hangeul",
            "žluťoučký kůň — café": "zlutoucky kun -- cafe",
            "\u0378\ud800\udfff\ufffe\uffff": "[?][?] [?] ",
            "\u0080ⓐ😀\U0010ffff": "",
            "😀\0北京\0café": "\0Bei Jing \0cafe",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(unidecode(text), expected)

    def test_str_subclass(self):
        class Text(str):
            pass

        for text in ("abc", "café", "北京", "😀", "a\0\ud800北京😀" * 64):
            self.assertIs(type(unidecode(Text(text))), str)
            self.assertEqual(unidecode(Text(text)), unidecode(text))

    def test_interned_strings(self):
        import sys

        for text, expected in (("abc", "abc"), ("olé", "ole"), ("北京", "Bei Jing "), ("a😀", "a")):
            text = sys.intern(text)
            self.assertEqual(unidecode(text), expected)

    def test_invalid_arguments(self):
        for value in (None, 123, b"bytes"):
            with self.assertRaises(TypeError):
                unidecode(value)
        with self.assertRaises(TypeError):
            unidecode()
        with self.assertRaises(TypeError):
            unidecode("a", txt="b")
        with self.assertRaises(TypeError):
            unidecode(text="a")

    @unittest.skipIf(reference is None, "install the dev dependencies for parity checks")
    def test_all_codepoints(self):
        # Compare each mapping separately, including lone surrogate code points.
        for cp in range(0x10000):
            char = chr(cp)
            self.assertEqual(unidecode(char), reference(char), f"U+{cp:04X}")
        # All supplementary characters are dropped. Check them in blocks.
        for start in range(0x10000, 0x110000, 4096):
            block = "".join(map(chr, range(start, start + 4096)))
            self.assertEqual(unidecode(block), reference(block))


if __name__ == "__main__":
    unittest.main()
